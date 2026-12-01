"""EXPORTS EVERY docs/*.md TO docs/pdf/*.pdf (PANDOC -> HTML -> HEADLESS CHROME).

    python tools/make_pdfs.py [NAME ...]  NEEDS pandoc AND google-chrome (OR chromium) ON THE PATH
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
REPO = "https://github.com/XENOPHIR/EQUIPMENT-ROOM-RENTAL-SYSTEM/blob/main/docs/"   # RELATIVE LINKS -> GITHUB
WIDE = {"04-TEST-PLAN-AND-REPORT", "07-TRACEABILITY-MATRIX"}      # MANY COLUMNS -> LANDSCAPE
CSS = """
@page { size: A4 %s; margin: 14mm 13mm; }
body { font-family: Arial, Helvetica, sans-serif; font-size: 10pt; line-height: 1.35; color: #111; }
h1 { font-size: 17pt; color: #00838f; margin: 0 0 2pt; }
h2 { font-size: 13pt; color: #00838f; border-bottom: 1.5pt solid #00acc1; padding-bottom: 2pt; margin-top: 16pt; }
h3 { font-size: 11pt; margin: 12pt 0 4pt; }
table { border-collapse: collapse; width: 100%%; margin: 6pt 0 10pt; font-size: %s; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #e0f7fa; text-align: left; }
th, td { border: 0.6pt solid #b0bec5; padding: 2.5pt 4pt; vertical-align: top; overflow-wrap: break-word; }
td:first-child, th:first-child { white-space: nowrap; }
code { font-family: Consolas, monospace; font-size: 0.92em; background: #f1f5f6; padding: 0 2pt; }
pre { background: #f1f5f6; padding: 6pt; font-size: 8.5pt; white-space: pre-wrap; }
img { max-width: 100%%; max-height: 245mm; display: block; margin: 6pt auto; page-break-inside: avoid; }
hr { border: 0; border-top: 0.8pt solid #cfd8dc; }
"""


def chrome() -> str:
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome"):
        if shutil.which(name):
            return name
    sys.exit("no Chrome / Chromium found")


def export(md: Path, out_dir: Path, browser: str) -> Path:
    wide = md.stem in WIDE
    css = md.with_suffix(".print.css")
    html = md.with_suffix(".print.html")           # NEXT TO THE .md, SO diagrams/... PATHS STILL WORK
    css.write_text(CSS % ("landscape" if wide else "portrait", "7.5pt" if wide else "8.5pt"), encoding="utf-8")
    subprocess.run(["pandoc", str(md), "-f", "gfm", "-t", "html5", "-s", "--metadata", f"title={md.stem}",
                    "-V", "title=", "-c", css.name, "-o", str(html)], check=True, cwd=md.parent)
    page = html.read_text(encoding="utf-8")     # A RELATIVE LINK WOULD BECOME file:///<LOCAL PATH> IN THE PDF
    page = re.sub(r'(<a\s[^>]*?href=")(?!https?:|#|mailto:)([^"]+)"',
                  lambda m: f'{m.group(1)}{REPO}{m.group(2)}"', page)
    html.write_text(page, encoding="utf-8")
    pdf = out_dir / f"{md.stem}.pdf"
    subprocess.run([browser, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", html.resolve().as_uri()], check=True, capture_output=True)
    html.unlink()
    css.unlink()
    return pdf


if __name__ == "__main__":
    out = DOCS / "pdf"
    out.mkdir(exist_ok=True)
    browser = chrome()
    names = set(sys.argv[1:])                   # OPTIONAL: ONLY THESE DOCUMENTS, e.g. 02-USE-CASES
    for md in sorted(DOCS.glob("*.md")):
        if names and md.stem not in names:
            continue
        print("PDF", export(md, out, browser).relative_to(ROOT))
