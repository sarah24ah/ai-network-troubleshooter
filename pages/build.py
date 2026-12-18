"""Build an isolated, static GitHub Pages tree from the dashboard's shared assets."""
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab.samples import demo_reports


def build():
    out = ROOT / "dist"
    out.mkdir(exist_ok=True)
    web = ROOT / "web"
    for asset in ("mark.svg", "style.css", "app.js"):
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
    (out / "config.json").write_text(json.dumps({"mode": "browser", "demos": demo_reports()}), encoding="utf-8")
    (out / ".nojekyll").write_bytes(b"")
    expected = {"index.html", "app.js", "browser.js", "mark.svg", "style.css", "config.json", ".nojekyll"}
    if {p.name for p in out.iterdir()} != expected:
        raise SystemExit("Unexpected content in dist. Inspect it before publishing.")
    print("Built seven public assets.")


if __name__ == "__main__":
    build()
