"""Validate a single website target without executing shell commands."""

import ipaddress
import re
from urllib.parse import quote, urlsplit, urlunsplit

from diagnostics.models import Target


def parse_target(raw: str) -> Target:
    """Accept an HTTP(S) URL or hostname and redact queries in its display URL.

    Fragments never reach the server. Credentials in URLs are rejected. Paths
    remain visible in reports, so review reports before sharing them.
    """
    if not isinstance(raw, str) or not raw or len(raw) > 4096:
        raise ValueError("Enter one website URL (at most 4096 characters).")
    if any(character.isspace() or ord(character) < 32 or ord(character) == 127 for character in raw):
        raise ValueError("URLs cannot contain whitespace or control characters; encode spaces as %20.")
    has_scheme = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", raw) is not None
    candidate = raw if has_scheme else "https://" + raw
    try:
        parts = urlsplit(candidate)
        scheme = parts.scheme.lower()
        if scheme not in {"http", "https"}:
            raise ValueError("Only http:// and https:// targets are supported.")
        if parts.username is not None or parts.password is not None:
            raise ValueError("Do not include a username or password in the URL.")
        hostname = parts.hostname
        explicit_port = parts.port
    except ValueError as exc:
        raise ValueError(str(exc)) from None
    if not hostname or "%" in hostname or "\\" in parts.netloc:
        raise ValueError("Enter a valid hostname or IP address; scoped IPv6 addresses are not supported.")
    try:
        address = ipaddress.ip_address(hostname)
        host = str(address)
        host_for_url = f"[{host}]" if address.version == 6 else host
    except ValueError:
        try:
            host = hostname.encode("idna").decode("ascii").lower()
        except UnicodeError:
            raise ValueError("The hostname cannot be converted to a valid DNS name.") from None
        labels = host.rstrip(".").split(".")
        label_pattern = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        if len(host.rstrip(".")) > 253 or not all(re.fullmatch(label_pattern, label) for label in labels):
            raise ValueError("Enter a valid hostname or bracketed IPv6 address.")
        host_for_url = host
    port = explicit_port if explicit_port is not None else (443 if scheme == "https" else 80)
    if not 1 <= port <= 65535:
        raise ValueError("The port must be between 1 and 65535.")
    # Keep an explicit port in Host, including a user-specified default port.
    authority = host_for_url + (f":{port}" if explicit_port is not None else "")
    path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=-._~")
    query = quote(parts.query, safe="%/?@!$&'()*+,;=:-._~")
    request_path = path + ("?" + query if query else "")
    display_url = urlunsplit((scheme, authority, path, "[redacted]" if query else "", ""))
    return Target(scheme, host, port, request_path, display_url, authority)
