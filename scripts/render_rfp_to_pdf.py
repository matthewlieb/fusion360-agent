#!/usr/bin/env python3
"""One-off: render a markdown RFP into a self-contained PDF via Chrome headless.

Usage:
    .venv/bin/python scripts/render_rfp_to_pdf.py \
        --md path/to/rfp.md \
        --out path/to/rfp.pdf

The script:
  1. Converts the markdown to HTML with the ``markdown`` library
  2. Inlines images referenced as ``/api/screenshots/*`` (so the PDF is self-contained)
  3. Adds simple print CSS (page size, fonts, code/table styling)
  4. Calls macOS Chrome headless with ``--print-to-pdf`` to produce the PDF
"""
from __future__ import annotations

import argparse
import base64
import mimetypes
import re
import subprocess
import tempfile
from pathlib import Path

import markdown as md

REPO_ROOT = Path(__file__).resolve().parents[1]
SCREENSHOT_DIR = REPO_ROOT / "data" / "screenshots"
DRAWINGS_DIR = REPO_ROOT / "data" / "drawings"

PRINT_CSS = """
@page { size: Letter; margin: 0.6in 0.5in; }
* { box-sizing: border-box; }
body {
  font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif;
  font-size: 10.5pt;
  line-height: 1.45;
  color: #1a1f24;
  max-width: 100%;
}
h1 { font-size: 18pt; border-bottom: 2px solid #444; padding-bottom: 4px; margin-top: 0; }
h2 { font-size: 13pt; border-bottom: 1px solid #ccc; padding-bottom: 2px; }
h3 { font-size: 11.5pt; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt; }
th, td { border: 1px solid #d0d4d9; padding: 5px 7px; text-align: left; vertical-align: top; }
th { background: #f3f5f8; }
code { background: #f3f5f8; padding: 1px 4px; border-radius: 3px; font-size: 9.5pt; }
pre { background: #f3f5f8; padding: 8px; border-radius: 4px; overflow-x: auto; }
blockquote { border-left: 3px solid #6cb6ff; padding: 4px 12px; color: #4a525c; margin: 8px 0; background: #f7faff; }
img { max-width: 100%; max-height: 5in; display: block; margin: 8px auto; border: 1px solid #d0d4d9; }
hr { border: none; border-top: 1px solid #d0d4d9; margin: 12px 0; }
a { color: #1f6feb; text-decoration: none; }
em { color: #4a525c; }
"""


def _data_uri(path: Path) -> str:
    mime = mimetypes.guess_type(str(path))[0] or "application/octet-stream"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def inline_image_refs(markdown_text: str) -> str:
    """Rewrite ``/api/screenshots/<name>`` and ``/api/drawings/<name>`` URLs in markdown
    to data: URIs (for images) or absolute file paths (for the drawing-PDF link), so the
    rendered PDF stays self-contained.
    """

    def replace(match: re.Match) -> str:
        full = match.group(0)
        url = match.group(1)
        if url.startswith("/api/screenshots/"):
            p = SCREENSHOT_DIR / url[len("/api/screenshots/"):]
            if p.exists():
                return full.replace(url, _data_uri(p))
        if url.startswith("/api/drawings/"):
            p = DRAWINGS_DIR / url[len("/api/drawings/"):]
            if p.exists():
                return full.replace(url, f"file://{p.resolve()}")
        return full

    return re.sub(r"\((/api/(?:screenshots|drawings)/[^)\s]+)\)", replace, markdown_text)


def render(md_path: Path, out_path: Path) -> None:
    raw = md_path.read_text(encoding="utf-8")
    inlined = inline_image_refs(raw)
    html_body = md.markdown(
        inlined,
        extensions=["tables", "fenced_code", "sane_lists"],
    )
    html = f"<!doctype html><html><head><meta charset='utf-8'><style>{PRINT_CSS}</style></head><body>{html_body}</body></html>"

    tmp_html = Path(tempfile.mkstemp(suffix=".html")[1])
    tmp_html.write_text(html, encoding="utf-8")

    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        chrome,
        "--headless=new",
        "--disable-gpu",
        "--no-pdf-header-footer",
        "--virtual-time-budget=5000",
        f"--print-to-pdf={out_path}",
        f"file://{tmp_html}",
    ]
    print("[render]", " ".join(cmd))
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0 or not out_path.exists():
        print("[render] chrome stderr:", res.stderr[:500])
        raise SystemExit(f"PDF render failed: {res.returncode}")
    print(f"[render] {out_path} ({out_path.stat().st_size} bytes)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--md", type=Path, required=True, help="markdown source path")
    ap.add_argument("--out", type=Path, required=True, help="output PDF path")
    args = ap.parse_args()
    render(args.md, args.out)


if __name__ == "__main__":
    main()
