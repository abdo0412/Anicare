r"""
Run the report WITHOUT a Django project (standalone test).
    pip install -r requirements.txt
    python run_sample.py
Creates sample_campaign_report.pdf in this folder.

It uses the real Django template engine, so the same template and the same
render_pdf helper will work unchanged inside the team's Django project.
Windows: WeasyPrint needs Pango. In PowerShell, in the same window, first run:
    $env:WEASYPRINT_DLL_DIRECTORIES = "C:\msys64\mingw64\bin"
"""
import django
from django.conf import settings

settings.configure(
    INSTALLED_APPS=["reports"],
    TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates",
                "APP_DIRS": True}],
)
django.setup()

from reports.pdf import render_pdf_bytes          # noqa: E402  (after django.setup)
from reports.sample_data import build_context     # noqa: E402

if __name__ == "__main__":
    pdf = render_pdf_bytes("reports/campaign_report.html", build_context())
    with open("sample_campaign_report.pdf", "wb") as f:
        f.write(pdf)
    print("OK: sample_campaign_report.pdf")
