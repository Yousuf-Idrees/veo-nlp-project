"""Milestone2_Report.md (+ figures in m2_outputs/) -> Milestone2_Report.pdf via headless Chrome."""

import subprocess
from pathlib import Path

import markdown

HERE = Path(__file__).parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = """
@page { size: A4; margin: 18mm 16mm; }
body { font-family: -apple-system, 'Helvetica Neue', 'Geeza Pro', Arial, sans-serif; font-size: 10.5pt;
       line-height: 1.45; color: #1d2430; }
h1 { font-size: 20pt; margin: 0 0 4pt; } h2 { font-size: 14pt; margin: 18pt 0 6pt; border-bottom: 1px solid #ccd;
padding-bottom: 3pt; page-break-after: avoid; } h3 { font-size: 11.5pt; margin: 12pt 0 4pt; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9pt; page-break-inside: avoid; }
th, td { border: 1px solid #c9ced8; padding: 3pt 5pt; text-align: left; vertical-align: top; }
th { background: #eef1f6; } tr:nth-child(even) td { background: #fafbfd; }
img { max-width: 100%; display: block; margin: 6pt auto; page-break-inside: avoid; }
code { font-size: 8.8pt; background: #f2f4f7; padding: 0 2pt; border-radius: 2pt; }
blockquote { border-left: 3px solid #9aa6b8; margin: 6pt 0; padding: 2pt 8pt; color: #3b4556; }
.ar, td:lang(ar) { direction: rtl; unicode-bidi: plaintext; }
td { unicode-bidi: plaintext; }
p, li { unicode-bidi: plaintext; }
"""


def main():
    md_text = (HERE / "Milestone2_Report.md").read_text(encoding="utf-8")
    body = markdown.markdown(md_text, extensions=["tables", "fenced_code", "sane_lists"])
    html = f"<!doctype html><html><head><meta charset='utf-8'><title>VEO Milestone 2 Report</title><style>{CSS}</style></head><body>{body}</body></html>"
    out_html = HERE / "Milestone2_Report.html"
    out_html.write_text(html, encoding="utf-8")
    pdf = HERE / "Milestone2_Report.pdf"
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", out_html.resolve().as_uri()], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"wrote {pdf} ({pdf.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
