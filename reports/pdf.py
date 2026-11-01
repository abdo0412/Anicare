"""
render_pdf: turn a Django template into a PDF with WeasyPrint.

Use in a Django view:

    from reports.pdf import render_pdf

    @login_required
    def campaign_report_pdf(request, campaign_id):
        campaign = get_object_or_404(Campaign, pk=campaign_id, veterinarian=request.user)
        context = campaign_report_context(campaign)      # services.py (later)
        return render_pdf(request, "reports/campaign_report.html", context,
                          filename=f"report-{campaign.reference}.pdf")
"""
from django.http import HttpResponse
from django.template.loader import render_to_string
from weasyprint import HTML


def render_pdf_bytes(template_name, context, request=None, base_url=None):
    """Render the template to HTML, then HTML to PDF. Returns the PDF as bytes."""
    html = render_to_string(template_name, context, request=request)
    # base_url is only needed for images or CSS files linked from the template.
    # The report keeps its CSS inside the template, so None is fine.
    return HTML(string=html, base_url=base_url).write_pdf()


def render_pdf(request, template_name, context, filename, inline=False):
    """Return an HttpResponse containing the PDF (download by default, or open in browser)."""
    pdf = render_pdf_bytes(template_name, context, request=request)
    response = HttpResponse(pdf, content_type="application/pdf")
    disposition = "inline" if inline else "attachment"
    response["Content-Disposition"] = f'{disposition}; filename="{filename}"'
    return response
