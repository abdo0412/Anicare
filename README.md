# Anicar: campaign report PDF (Member B)

Builds the campaign report (FP6, approved "Anicar project template") as a PDF with WeasyPrint.

## Files
| File | What it does |
|---|---|
| `reports/templates/reports/campaign_report.html` | The report layout (HTML + CSS, A4 portrait, black-and-white friendly) |
| `reports/calculations.py` | All numbers: not vaccinated, coverage, TOTAL row, batch balance. Pure Python. |
| `reports/sample_data.py` | FAKE data with the same keys the real data will have |
| `reports/pdf.py` | `render_pdf` / `render_pdf_bytes`: template -> PDF |
| `reports/tests.py` | 11 tests for the calculations |
| `run_sample.py` | Makes a sample PDF without a Django project |

## Run it (PowerShell, venv active)
```
pip install -r requirements.txt
$env:WEASYPRINT_DLL_DIRECTORIES = "C:\msys64\mingw64\bin"
python -m unittest reports.tests -v
python run_sample.py
```
The PDF is `sample_campaign_report.pdf`.

## Use it in the team's Django project
1. Copy the `reports/` folder into the project and add `"reports"` to `INSTALLED_APPS`.
2. Add a view and a URL:
```python
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from reports.pdf import render_pdf

@login_required
def campaign_report_pdf(request, campaign_id):
    campaign = get_object_or_404(Campaign, pk=campaign_id, veterinarian=request.user)  # permission rule
    context = campaign_report_context(campaign)   # services.py: real queries, same keys as sample_data.py
    return render_pdf(request, "reports/campaign_report.html", context, f"report-{campaign.pk}.pdf")
```
3. Write `services.py`: replace the fake data in `sample_data.build_context()` with `Sum` / `Count` queries on A's and C's models. The template does not change.

## Open decisions (confirm before relying on them)
- **Coverage denominator:** `build_context(coverage_basis="target")` or `"presented"`. The form asks to state which one is used, and the report prints it.
- **Expected remaining doses** = total received - doses used - (broken/lost vials x doses per vial). This is a PROPOSAL for Member A and the veterinarian to confirm. Sealed and empty returned vials are not subtracted.
- **Header notice** ("not an official government form") comes from `template_notice`. Set it to `""` once the veterinarian validates the form.
- Dates are plain text in the sample. With real data, format them with Django's `date` filter.
