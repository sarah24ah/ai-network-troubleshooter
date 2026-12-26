"""Build an isolated, static GitHub Pages tree from the dashboard's shared assets."""
import argparse
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab.samples import demo_reports


def build(cloud_origin=None):
    config = {"mode": "browser", "demos": demo_reports()}
    if cloud_origin is not None:
        if not re.fullmatch(r"https://[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\.onrender\.com", cloud_origin):
            raise ValueError("Expected an HTTPS Render origin without a port, path or trailing slash.")
        config["cloudOrigin"] = cloud_origin
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    web = ROOT / "web"
    shared = {"mark.svg", "style.css", "app.js", "timing.js", "signal-v1.mp4", "signal-poster.webp", "http-code.png"}
    for asset in shared:
        shutil.copyfile(web / asset, out / asset)
    shutil.copyfile(ROOT / "pages/browser.js", out / "browser.js")
    # All asset references must be relative to the GitHub project subdirectory.
    markup = (web / "index.html").read_text(encoding="utf-8")
    markup = markup.replace('href="/', 'href="./').replace('src="/', 'src="./')
    tag = '<script defer src="./app.js"></script>'
    assert tag in markup
    markup = markup.replace(tag, '<script defer src="./browser.js"></script>\n  ' + tag)
    policy = ("default-src 'self'; connect-src 'self' https://dns.google https://api.github.com; "
              "script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'")
    markup = markup.replace("<title>", f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n  <title>')
    (out / "index.html").write_text(markup, encoding="utf-8")
    (out / "config.json").write_text(json.dumps(config), encoding="utf-8")
    (out / ".nojekyll").write_bytes(b"")
    expected = shared | {"index.html", "browser.js", "config.json", ".nojekyll"}
    if {p.name for p in out.iterdir()} != expected:
        raise SystemExit("Unexpected content in dist. Inspect it before publishing.")
    print(f"Built {len(expected)} public assets.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cloud-origin", help="Verified Render origin for the full diagnostics link")
    build(parser.parse_args().cloud_origin)
