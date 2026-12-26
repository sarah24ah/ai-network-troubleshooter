"""Public, single-worker Flask entry point. The desktop server remains separate."""

import os
from pathlib import Path
import secrets
from threading import BoundedSemaphore

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from cloud_policy import BlockedTarget, RunBudget, client_key, cloud_target, endpoint, hostname, require_public
from diagnostics.runner import run_diagnostics
from lab.samples import demo_reports
from public_https import DestinationBusy, check_website

WEB = Path(__file__).resolve().parent / "web"
ASSETS = {"style.css", "timing.js", "mark.svg", "app.js", "signal-v1.mp4", "signal-poster.webp", "http-code.png"}


def create_app():
    app = Flask(__name__, static_folder=None)
    app.config.update(MAX_CONTENT_LENGTH=2048, DEBUG=False)
    render_host = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    public_enabled = os.getenv("PUBLIC_HTTPS_CHECKS", "").strip().lower() == "on"
    extra = os.getenv("APPROVED_HOSTS", "").split(",")
    hosts = tuple(dict.fromkeys(hostname(h) for h in [render_host, *extra] if h.strip()))
    if len(hosts) > 20:
        raise ValueError("Use up to 20 approved hosts including the Render hostname.")
    origin = os.getenv("PUBLIC_ORIGIN", "").strip().rstrip("/")
    if not origin and render_host:
        origin = "https://" + hostname(render_host)
    if not origin:
        # Local staging only. An unconfigured service never trusts a client-supplied Host.
        origin = "http://127.0.0.1:8000"
    if origin != "http://127.0.0.1:8000":
        if not origin.startswith("https://") or origin != "https://" + hostname(origin[8:]):
            raise ValueError("PUBLIC_ORIGIN must be a complete HTTPS origin.")
    token = secrets.token_urlsafe(32)
    budget = RunBudget()
    destinations = RunBudget(per_target=3)
    slots = BoundedSemaphore(2)

    @app.after_request
    def headers(response):
        response.headers.update({
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "same-origin",
            "Cross-Origin-Resource-Policy": "same-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            "Content-Security-Policy": (
                "default-src 'self'; connect-src 'self'; form-action 'none'; "
                "base-uri 'none'; object-src 'none'; frame-ancestors 'none'"
            ),
        })
        return response

    @app.errorhandler(HTTPException)
    def http_error(error):
        messages = {400: "Malformed request.", 413: "Request too large.", 415: "Expected JSON."}
        return jsonify(error=messages.get(error.code, "Request unavailable.")), error.code

    @app.get("/")
    def home():
        return send_from_directory(WEB, "index.html")

    @app.get("/<filename>")
    def asset(filename):
        if filename not in ASSETS:
            return jsonify(error="Page not found."), 404
        return send_from_directory(WEB, filename)

    @app.get("/healthz")
    def health():
        return jsonify(status="ok")

    @app.get("/api/config")
    def config():
        return jsonify(mode="cloud", publicHttps=public_enabled, hosts=hosts, urls={h: endpoint(h) for h in hosts},
                       token=token, demos=demo_reports())

    @app.post("/api/run")
    def run():
        # This is a public endpoint. The origin and token checks deter cross-site
        # submissions. The destination and workload limits apply to every caller.
        if (request.headers.get("Origin") != origin or request.host != origin.split("://")[1]
                or request.headers.get("X-Dashboard-Token") != token):
            return jsonify(error="Refresh the dashboard at its original web address and try again."), 403
        if request.query_string:
            return jsonify(error="Do not include query parameters."), 400
        if request.mimetype != "application/json":
            return jsonify(error="Expected a JSON request."), 415
        if request.content_length is None or request.content_length > app.config["MAX_CONTENT_LENGTH"]:
            return jsonify(error="Invalid request size."), 413
        try:
            data = request.get_json(silent=True)
        except RecursionError:
            data = None
        if not isinstance(data, dict) or set(data) != {"target", "timeout"}:
            return jsonify(error="Provide one hostname and a stage timeout."), 400
        timeout = data["timeout"]
        if type(timeout) not in (float, int) or timeout not in (2, 5):
            return jsonify(error="Choose a two or five second stage timeout."), 400
        try:
            url, public = cloud_target(data["target"], hosts, public_enabled)
        except BlockedTarget as error:
            return jsonify(error=str(error)), 403
        except ValueError as error:
            return jsonify(error=str(error)), 400
        if not slots.acquire(blocking=False):
            return jsonify(error="Both test slots are busy. Try again shortly."), 429, {"Retry-After": "5"}
        try:
            visitor = client_key(request.remote_addr, request.headers.get("X-Forwarded-For", ""), bool(render_host))
            if not budget.reserve(url, visitor):
                raise DestinationBusy
            if public:
                report = check_website(url, timeout, destinations)
            else:
                report = run_diagnostics(url, timeout, address_policy=require_public)
        except DestinationBusy:
            return jsonify(error="Test limit reached. Please wait a minute."), 429, {"Retry-After": "60"}
        except BlockedTarget as error:
            return jsonify(error=str(error)), 403
        except Exception:
            app.logger.error("Diagnostic could not complete.")
            return jsonify(error="The cloud check was interrupted. Try again later."), 503
        finally:
            slots.release()
        report["source"] = "cloud"
        report["collector"] = {"location": "cloud server", "connection_mode": "direct"}
        report["limitations"][0] = "Measured from the hosting server. The visitor's connection was not tested."
        return jsonify(report)

    return app


app = create_app()
