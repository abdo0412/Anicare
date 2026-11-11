"""
render_pdf: turn a Django template into a PDF with WeasyPrint.
"""
from django.http import HttpResponse
from django.template.loader import render_to_string


def render_pdf_bytes(template_name, context, request=None, base_url=None):
    """Render the template to HTML, then HTML to PDF. Returns the PDF as bytes."""
    from weasyprint import HTML

    html = render_to_string(template_name, context, request=request)
    return HTML(string=html, base_url=base_url).write_pdf()


def render_pdf(request, template_name, context, filename, inline=False):
    """Return an HttpResponse containing the PDF (download by default, or open in browser)."""
    pdf = render_pdf_bytes(template_name, context, request=request)
    response = HttpResponse(pdf, content_type="application/pdf")
    disposition = "inline" if inline else "attachment"
    response["Content-Disposition"] = f'{disposition}; filename="{filename}"'
    return response
