"""Builds the three dashboard pages from templates + generated JSON.
Run after generate_data.py:  python build_site.py
"""
from pathlib import Path

G = Path(__file__).resolve().parent
ROOT = G.parent
T = G / "templates"
css = (T / "shared.css").read_text()
js = (T / "shared.js").read_text()

PAGES = {
    "d1": "01-inventory-control-tower",
    "d2": "02-pnl-variance",
    "d3": "03-working-capital",
    "d5": "05-inventory-to-cash",
    "d6": "06-validate",
}
for key, folder in PAGES.items():
    html = (T / f"{key}.html").read_text()
    data = (G / "build" / f"{key}.json").read_text()
    html = html.replace("/*__CSS__*/", css).replace("/*__JS__*/", js).replace("/*__DATA__*/", data)
    (ROOT / folder / "index.html").write_text(html)
    print("built", folder)
