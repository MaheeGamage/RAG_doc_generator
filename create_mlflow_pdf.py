#!/usr/bin/env .venv/bin/python3
"""
MLflow Classic-ML Docs → PDF
============================
Converts all Markdown/MDX files under mlflow-repo/docs/docs/classic-ml
into a single, well-structured PDF with a clickable table of contents.

Requirements
------------
    python3 -m venv .venv
    .venv/bin/pip install markdown weasyprint

Usage
-----
    .venv/bin/python create_mlflow_pdf.py                        # default output
    .venv/bin/python create_mlflow_pdf.py --output my_docs.pdf   # custom path
"""

import argparse
import re
import sys
from pathlib import Path

# ── dependency check ────────────────────────────────────────────────────────
try:
    import markdown as md_lib
except ImportError:
    sys.exit("Missing dependency: run  .venv/bin/pip install markdown weasyprint")

try:
    from weasyprint import HTML, CSS
except ImportError:
    sys.exit("Missing dependency: run  .venv/bin/pip install weasyprint")

# ── constants ────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).parent / "mlflow-repo"
CLASSIC_ML_DIR = REPO_ROOT / "docs" / "docs" / "classic-ml"
DEFAULT_OUTPUT = Path(__file__).parent / "mlflow_classic_ml_docs.pdf"

# Section order mirrors the Docusaurus sidebar
SECTION_ORDER = [
    "getting-started",
    "tracking",
    "model",
    "model-registry",
    "traditional-ml",
    "deep-learning",
    "deployment",
    "evaluation",
    "dataset",
    "search",
    "mlflow-3",
    "projects",
    "docker",
    "plugins",
    "webhooks",
    "tutorials-and-examples",
    "community-model-flavors",
]

# ── MDX / JSX cleaning ───────────────────────────────────────────────────────

def clean_mdx(text: str) -> str:
    """Strip MDX-specific syntax, returning clean Markdown."""

    # 1. Remove YAML front-matter
    text = re.sub(r"^---\s*\n.*?\n---\s*\n", "", text, flags=re.DOTALL)

    # 2. Remove ESM import / export statements
    text = re.sub(r"^import\s+.*?;\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^export\s+.*?;\s*$", "", text, flags=re.MULTILINE)

    # 3. Remove multi-line JSX block components (e.g. <Tabs>, <CardGroup>, etc.)
    #    We iterate several times to handle nesting.
    for _ in range(6):
        text = re.sub(
            r"<([A-Z][A-Za-z0-9]*)(\s[^>]*)?>.*?</\1>",
            "",
            text,
            flags=re.DOTALL,
        )

    # 4. Remove remaining self-closing JSX tags  <Component ... />
    text = re.sub(r"<[A-Z][A-Za-z0-9]*(?:\s[^>]*)?\s*/>", "", text)

    # 5. Remove <figure> / <figcaption> wrappers but keep alt-text
    text = re.sub(r"<figcaption>(.*?)</figcaption>", r"\n*\1*\n", text, flags=re.DOTALL)
    text = re.sub(r"</?figure>", "", text)

    # 6. Remove inline JSX expressions  {someVar}  or  {`template`}
    text = re.sub(r"\{[^}]*\}", "", text)

    # 7. Clean up remaining HTML-like lowercase tags that are not standard MD
    #    (keep <a>, <strong>, <em>, <code>, <pre>, <ul>, <ol>, <li>, <p>,
    #    <h1-h6>, <br>, <hr>, <img>, <table>, <tr>, <td>, <th>, <thead>, <tbody>)
    KEEP = {
        "a", "strong", "em", "code", "pre", "ul", "ol", "li", "p",
        "h1", "h2", "h3", "h4", "h5", "h6", "br", "hr", "img",
        "table", "tr", "td", "th", "thead", "tbody", "blockquote",
    }
    def drop_unknown_tag(m):
        tag = m.group(1).lower()
        return m.group(0) if tag in KEEP else ""
    text = re.sub(r"</?([a-z][a-zA-Z0-9]*)(?:\s[^>]*)?>", drop_unknown_tag, text)

    # 8. Collapse excessive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


# ── file collection ───────────────────────────────────────────────────────────

def collect_files() -> list[tuple[str, Path]]:
    """
    Return (section_label, path) pairs in sidebar order.
    The root index.mdx comes first, then each section in SECTION_ORDER.
    """
    root_index = CLASSIC_ML_DIR / "index.mdx"
    files: list[tuple[str, Path]] = []

    if root_index.exists():
        files.append(("MLflow Classic ML", root_index))

    for section in SECTION_ORDER:
        section_dir = CLASSIC_ML_DIR / section
        if not section_dir.is_dir():
            continue
        # Collect all .md / .mdx inside this section, sorted so index comes first
        section_files = sorted(
            section_dir.rglob("*.md*"),
            key=lambda p: (0 if p.name.startswith("index") else 1, str(p)),
        )
        for f in section_files:
            label = section.replace("-", " ").title()
            files.append((label, f))

    # Catch any files not covered by SECTION_ORDER
    covered = {f for _, f in files}
    for f in sorted(CLASSIC_ML_DIR.rglob("*.md*")):
        if f not in covered and f.name.startswith("index"):
            files.append(("Other", f))

    return files


# ── TOC builder ───────────────────────────────────────────────────────────────

def build_toc(files: list[tuple[str, Path]]) -> str:
    """Build an HTML table of contents."""
    items: list[str] = []
    current_section = None
    for section, path in files:
        if section != current_section:
            items.append(f'<li class="toc-section">{section}</li>')
            current_section = section
        # Derive a human-readable title from parent directory name
        parts = path.relative_to(CLASSIC_ML_DIR).parts
        if len(parts) == 1:
            title = "Overview"
        else:
            title = " › ".join(
                p.replace("-", " ").title()
                for p in parts[:-1]  # skip filename
            )
        anchor = "doc-" + re.sub(r"[^a-z0-9]+", "-", str(path.relative_to(CLASSIC_ML_DIR)).lower())
        items.append(f'  <li><a href="#{anchor}">{title}</a></li>')

    return "<ul class='toc'>\n" + "\n".join(items) + "\n</ul>"


# ── markdown → HTML conversion ────────────────────────────────────────────────

MD_EXTENSIONS = [
    "extra",        # tables, fenced code, footnotes
    "codehilite",   # syntax-highlighted code blocks
    "toc",          # generates a toc (we don't use it, but it slugifies headings)
    "nl2br",        # newline → <br>
    "sane_lists",
]

def file_to_html(section: str, path: Path) -> str:
    """Convert a single MDX/MD file to an HTML fragment."""
    raw = path.read_text(encoding="utf-8", errors="replace")
    clean = clean_mdx(raw)
    converter = md_lib.Markdown(extensions=MD_EXTENSIONS)
    body = converter.convert(clean)

    anchor = "doc-" + re.sub(r"[^a-z0-9]+", "-", str(path.relative_to(CLASSIC_ML_DIR)).lower())

    return f'<article id="{anchor}" class="doc-page">\n{body}\n</article>\n'


# ── CSS styling ───────────────────────────────────────────────────────────────

STYLE = """
@page {
    size: A4;
    margin: 2cm 2.2cm 2.5cm 2.2cm;
    @bottom-center {
        content: "MLflow Classic ML Documentation  ·  Page " counter(page) " of " counter(pages);
        font-size: 8pt;
        color: #888;
    }
}

/* ── cover page ── */
.cover {
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: center;
    height: 250mm;
    text-align: center;
    page-break-after: always;
}
.cover h1 { font-size: 32pt; color: #0194E2; margin-bottom: 0.3em; }
.cover p  { font-size: 13pt; color: #555; }

/* ── table of contents ── */
.toc-page { page-break-after: always; }
.toc-page h2 { font-size: 18pt; color: #0194E2; border-bottom: 2px solid #0194E2; padding-bottom: 4px; }
ul.toc { list-style: none; padding: 0; }
ul.toc li { padding: 1px 0; font-size: 9pt; }
ul.toc li.toc-section {
    margin-top: 10px;
    font-weight: bold;
    font-size: 10pt;
    color: #0194E2;
    text-transform: uppercase;
    letter-spacing: 0.05em;
}
ul.toc a { color: #333; text-decoration: none; }
ul.toc a:hover { text-decoration: underline; }

/* ── document body ── */
body {
    font-family: "Helvetica Neue", Helvetica, Arial, sans-serif;
    font-size: 10pt;
    line-height: 1.65;
    color: #222;
}

h1 { font-size: 22pt; color: #0194E2; margin-top: 0; }
h2 { font-size: 16pt; color: #1A6490; border-bottom: 1px solid #dde; padding-bottom: 3px; }
h3 { font-size: 13pt; color: #1A6490; }
h4 { font-size: 11pt; }

/* ── code ── */
code {
    font-family: "Courier New", Courier, monospace;
    font-size: 8.5pt;
    background: #f4f6f8;
    padding: 1px 4px;
    border-radius: 3px;
}
pre {
    background: #f4f6f8;
    border-left: 3px solid #0194E2;
    padding: 10px 14px;
    overflow-x: auto;
    font-size: 8pt;
    border-radius: 4px;
    white-space: pre-wrap;
    word-break: break-word;
}
pre code { background: none; padding: 0; }

/* ── tables ── */
table {
    border-collapse: collapse;
    width: 100%;
    font-size: 9pt;
    margin: 12px 0;
}
th { background: #0194E2; color: #fff; padding: 6px 10px; text-align: left; }
td { border: 1px solid #dde; padding: 5px 10px; }
tr:nth-child(even) td { background: #f8f9fc; }

/* ── blockquotes ── */
blockquote {
    border-left: 4px solid #0194E2;
    margin: 10px 0;
    padding: 6px 14px;
    background: #eef6fc;
    color: #444;
    font-style: italic;
}

/* ── page breaks ── */
.doc-page {
    page-break-after: always;
}
"""


# ── main ─────────────────────────────────────────────────────────────────────

def main(output: Path) -> None:
    print(f"Collecting files from: {CLASSIC_ML_DIR}")
    files = collect_files()
    print(f"  → {len(files)} documents found")

    print("Building TOC …")
    toc_html = build_toc(files)

    print("Converting Markdown → HTML …")
    doc_fragments = []
    for i, (section, path) in enumerate(files, 1):
        rel = path.relative_to(CLASSIC_ML_DIR)
        print(f"  [{i:3}/{len(files)}]  {rel}")
        doc_fragments.append(file_to_html(section, path))

    # Assemble full HTML document
    full_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>MLflow Classic ML Documentation</title>
</head>
<body>

<!-- COVER PAGE -->
<div class="cover">
  <h1>MLflow<br>Classic ML Documentation</h1>
  <p>Generated from the official MLflow source repository</p>
  <p style="color:#aaa;font-size:9pt;">mlflow-repo/docs/docs/classic-ml</p>
</div>

<!-- TABLE OF CONTENTS -->
<div class="toc-page">
  <h2>Table of Contents</h2>
  {toc_html}
</div>

<!-- DOCUMENTATION CONTENT -->
{''.join(doc_fragments)}

</body>
</html>"""

    print(f"\nRendering PDF → {output} …")
    HTML(string=full_html, base_url=str(CLASSIC_ML_DIR)).write_pdf(
        str(output),
        stylesheets=[CSS(string=STYLE)],
    )
    size_mb = output.stat().st_size / 1_048_576
    print(f"Done!  PDF saved: {output}  ({size_mb:.1f} MB)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate MLflow Classic ML PDF")
    parser.add_argument(
        "--output", "-o",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output PDF path (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args()
    main(args.output)
