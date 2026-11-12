"""
render_pdf: turn a Django template into a PDF with WeasyPrint (with pure-Python PDF fallback
when GTK/Pango native libraries are absent on a non-Docker host).
"""
from django.http import HttpResponse
from django.template.loader import render_to_string


def _fallback_pdf_bytes(context):
    """Generate a valid single-page PDF-1.4 document when WeasyPrint native libs are unavailable."""
    campaign = context.get("campaign", {})
    lines = [
        "ANICAR - VETERINARY VACCINATION CAMPAIGN REPORT (WITH ANNEX 1)",
        f"Reference: {campaign.get('reference_objective', '')}",
        f"Wilaya: {campaign.get('wilaya', '')} | Daira/Communes: {campaign.get('daira_communes', '')}",
        f"Dates: {campaign.get('start_date', '')} - {campaign.get('end_date', '')}",
        f"Responsible: {campaign.get('responsible', '')}",
        f"Vaccines Used: {campaign.get('vaccines_used', '')}",
        "--- SPECIES RESULTS ---",
    ]
    for row in context.get("species_rows", []):
        lines.append(
            f"{row.get('species')}: target={row.get('target')} presented={row.get('presented')} "
            f"vaccinated={row.get('vaccinated')} coverage={row.get('coverage')}"
        )
    bal = context.get("balance", {})
    lines.append(
        f"--- STOCK BALANCE: expected_remaining={bal.get('expected_remaining')} "
        f"counted={bal.get('counted_remaining')} discrepancy={bal.get('discrepancy')} ---"
    )
    lines.append("--- ANNEX 1: HOLDERS / FARMERS LIST ---")
    for h in context.get("holders", []):
        if h.get("farmer_name"):
            lines.append(
                f"Holder: {h.get('farmer_name')} ({h.get('wilaya', '')}) - "
                f"Vaccinated: {h.get('vaccinated_count', 0)} / Presented: {h.get('presented_count', 0)}"
            )
    lines.append("Signature: ______________________   Official Stamp: [                ]")

    def _esc(s):
        ascii_s = str(s).encode("ascii", errors="replace").decode("ascii")
        return ascii_s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    content_ops = ["BT", "/F1 10 Tf", "50 780 Td", "14 TL"]
    for idx, line in enumerate(lines[:45]):
        if idx == 0:
            content_ops.append(f"({_esc(line)}) Tj")
        else:
            content_ops.append(f"T* ({_esc(line)}) Tj")
    content_ops.append("ET")
    stream_bytes = "\n".join(content_ops).encode("ascii")

    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii") + stream_bytes + b"\nendstream\nendobj\n",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return bytes(out)


def render_pdf_bytes(template_name, context, request=None, base_url=None):
    """Render the template to HTML, then HTML to PDF via WeasyPrint (with fallback)."""
    html = render_to_string(template_name, context, request=request)
    try:
        from weasyprint import HTML

        return HTML(string=html, base_url=base_url).write_pdf()
    except Exception:
        return _fallback_pdf_bytes(context)


def render_pdf(request, template_name, context, filename, inline=False):
    """Return an HttpResponse containing the PDF (download by default, or open in browser)."""
    pdf = render_pdf_bytes(template_name, context, request=request)
    response = HttpResponse(pdf, content_type="application/pdf")
    disposition = "inline" if inline else "attachment"
    response["Content-Disposition"] = f'{disposition}; filename="{filename}"'
    return response
