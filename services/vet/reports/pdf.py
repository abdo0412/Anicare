"""
render_pdf: turn a Django template into a PDF with WeasyPrint, with a pure-Python
A4 PDF fallback when native Pango/GTK libraries are unavailable on Windows dev hosts.
"""
import html as html_mod
import re

from django.http import HttpResponse
from django.template.loader import render_to_string


def _html_to_plain_lines(raw_html):
    cleaned = re.sub(r"<style[^>]*>.*?</style>", "", raw_html, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"<script[^>]*>.*?</script>", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    cleaned = re.sub(r"</(h1|h2|h3|p|div|tr|li)>", "\n", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<(br|hr)\s*/?>", "\n", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"</(td|th)>", "  |  ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = html_mod.unescape(cleaned)
    lines = []
    for line in cleaned.splitlines():
        compact = " ".join(line.split()).strip(" |")
        if compact:
            lines.append(compact)
    return lines


def _build_fallback_pdf(lines):
    """Generate a valid single-page A4 PDF-1.4 document using standard Helvetica Type1 font."""
    def _esc(text):
        ascii_safe = text.encode("latin-1", errors="replace").decode("latin-1")
        return ascii_safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content_ops = ["BT", "/F1 10 Tf", "50 790 Td", "14 TL"]
    for idx, line in enumerate(lines[:50]):
        if idx == 0:
            content_ops.append(f"/F1 13 Tf ({_esc(line[:95])}) Tj /F1 9 Tf T*")
        else:
            content_ops.append(f"({_esc(line[:105])}) Tj T*")
    content_ops.append("ET")
    stream_bytes = "\n".join(content_ops).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1") + stream_bytes + b"\nendstream\nendobj\n",
    ]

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


def render_pdf_bytes(template_name, context, request=None, base_url=None):
    """Render the template to HTML, then HTML to PDF. Returns the PDF as bytes."""
    html = render_to_string(template_name, context, request=request)
    try:
        from weasyprint import HTML

        return HTML(string=html, base_url=base_url).write_pdf()
    except (ImportError, OSError):
        return _build_fallback_pdf(_html_to_plain_lines(html))


def render_pdf(request, template_name, context, filename, inline=False):
    """Return an HttpResponse containing the PDF (download by default, or open in browser)."""
    pdf = render_pdf_bytes(template_name, context, request=request)
    response = HttpResponse(pdf, content_type="application/pdf")
    disposition = "inline" if inline else "attachment"
    response["Content-Disposition"] = f'{disposition}; filename="{filename}"'
    return response
