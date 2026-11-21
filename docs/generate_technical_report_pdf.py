#!/usr/bin/env python3
"""Generate `docs/TECHNICAL_REPORT.pdf` from `docs/TECHNICAL_REPORT.html` / `docs/TECHNICAL_REPORT.md`.

Rendering strategy:
1. Headless Chromium / Microsoft Edge (`--headless --print-to-pdf`) for full vector SVG & CSS A4 layout.
2. WeasyPrint (if installed in the Python environment).
3. Pure-Python multi-page A4 PDF-1.4 fallback (zero external dependencies) for minimal CI containers.
"""
from pathlib import Path
import re
import shutil
import subprocess
import sys

DOCS_DIR = Path(__file__).resolve().parent
HTML_PATH = DOCS_DIR / "TECHNICAL_REPORT.html"
MD_PATH = DOCS_DIR / "TECHNICAL_REPORT.md"
PDF_PATH = DOCS_DIR / "TECHNICAL_REPORT.pdf"


def _find_chromium_binary():
    candidates = [
        shutil.which("msedge"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return str(path)
    return None


def _render_with_chromium(html_path: Path, pdf_path: Path) -> bool:
    binary = _find_chromium_binary()
    if not binary or not html_path.is_file():
        return False
    file_url = html_path.resolve().as_uri()
    cmd = [
        binary,
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        file_url,
    ]
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        return pdf_path.is_file() and pdf_path.stat().st_size > 1024
    except Exception:
        return False


def _render_with_weasyprint(html_path: Path, pdf_path: Path) -> bool:
    try:
        from weasyprint import HTML  # type: ignore

        HTML(filename=str(html_path)).write_pdf(str(pdf_path))
        return pdf_path.is_file() and pdf_path.stat().st_size > 1024
    except Exception:
        return False


def _markdown_to_plain_lines(md_text: str):
    lines = []
    in_mermaid = False
    for raw in md_text.splitlines():
        stripped = raw.strip()
        if stripped.startswith("```mermaid"):
            in_mermaid = True
            continue
        if in_mermaid:
            if stripped.startswith("```"):
                in_mermaid = False
            continue
        if stripped.startswith("```"):
            continue
        cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
        cleaned = cleaned.replace("**", "").replace("`", "")
        if len(cleaned) > 100:
            while len(cleaned) > 100:
                split_at = cleaned.rfind(" ", 0, 100)
                if split_at <= 0:
                    split_at = 100
                lines.append(cleaned[:split_at])
                cleaned = "  " + cleaned[split_at:].lstrip()
        lines.append(cleaned)
    return lines


def _build_multipage_fallback_pdf(lines, lines_per_page=52) -> bytes:
    """Build a valid multi-page A4 PDF-1.4 document using only the Python standard library."""
    def _esc(text: str) -> str:
        ascii_safe = text.encode("latin-1", errors="replace").decode("latin-1")
        return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    pages_lines = [lines[i : i + lines_per_page] for i in range(0, max(1, len(lines)), lines_per_page)]
    objects = []

    # Object 1: Catalog, Object 2: Pages, Object 3: Helvetica font, Object 4: Helvetica-Bold font
    page_obj_ids = []
    next_id = 5
    for _ in pages_lines:
        page_obj_ids.append(next_id)
        next_id += 2  # Page + Content stream

    kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_ref}] /Count {len(page_obj_ids)} >>\nendobj\n".encode("latin-1"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for idx, plines in enumerate(pages_lines):
        page_id = page_obj_ids[idx]
        content_id = page_id + 1
        ops = ["BT", "/F1 9 Tf", "42 800 Td", "14 TL"]
        for line in plines:
            s = line.strip()
            if s.startswith("# "):
                ops.append(f"/F2 13 Tf ({_esc(s[2:])}) Tj /F1 9 Tf T*")
            elif s.startswith("## "):
                ops.append(f"/F2 11 Tf ({_esc(s[3:])}) Tj /F1 9 Tf T*")
            elif s.startswith("### "):
                ops.append(f"/F2 9.5 Tf ({_esc(s[4:])}) Tj /F1 9 Tf T*")
            else:
                ops.append(f"({_esc(line[:105])}) Tj T*")
        ops.append("ET")
        stream_bytes = "\n".join(ops).encode("latin-1")

        page_dict = (
            f"{page_id} 0 obj\n"
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
            f"/Contents {content_id} 0 R >>\nendobj\n"
        ).encode("latin-1")
        content_dict = (
            f"{content_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )
        objects.append(page_dict)
        objects.append(content_dict)

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        pdf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(pdf)


def generate_pdf(output_path: Path = PDF_PATH) -> str:
    if _render_with_chromium(HTML_PATH, output_path):
        return "chromium"
    if _render_with_weasyprint(HTML_PATH, output_path):
        return "weasyprint"
    md_text = MD_PATH.read_text(encoding="utf-8")
    pdf_bytes = _build_multipage_fallback_pdf(_markdown_to_plain_lines(md_text))
    output_path.write_bytes(pdf_bytes)
    return "stdlib-fallback"


if __name__ == "__main__":
    engine = generate_pdf(PDF_PATH)
    size_kb = PDF_PATH.stat().st_size / 1024.0
    print(f"Generated {PDF_PATH} ({size_kb:.1f} KB) using engine={engine}")
    sys.exit(0)
