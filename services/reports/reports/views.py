from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

import amqp_client
import consul_client
from .calculations import SPECIES, campaign_balance, pad, species_results
from .models import StoredReport
from .pdf import render_pdf, render_pdf_bytes
from .sample_data import build_context



def _build_context_from_vet_data(data, basis="presented"):
    if basis not in ("target", "presented"):
        basis = "presented"

    raw_species = data.get("species_rows") or []
    by_name = {r["species"]: r for r in raw_species if "species" in r}
    normalized_species = []
    for name in SPECIES:
        row = by_name.get(name, {"target": 0, "presented": 0, "vaccinated": 0})
        vac = int(row.get("vaccinated", 0))
        pres = max(int(row.get("presented", 0)), vac)
        targ = max(int(row.get("target", 0)), pres)
        normalized_species.append({"species": name, "target": targ, "presented": pres, "vaccinated": vac})

    batch_inputs = data.get("batches") or []
    balance = campaign_balance(batch_inputs)
    raw_holders = data.get("holders") or []
    holders = pad(
        raw_holders,
        5,
        {
            "farmer_id": "",
            "farmer_name": "",
            "wilaya": "",
            "phone": "",
            "presented_count": "",
            "vaccinated_count": "",
            "doses_administered": "",
            "batch_numbers": "",
            "animal_tags": "",
        },
    )

    campaign_info = data.get("campaign") or {}
    context = {
        "template_notice": (
            "ANICAR project template - not an official government form. "
            "Working template: adapt and validate with the competent "
            "Algerian veterinary service before official use."
        ),
        "campaign": {
            "wilaya": campaign_info.get("wilaya", "—"),
            "daira_communes": campaign_info.get("location", "—"),
            "reference_objective": f"CAMP-{campaign_info.get('id', '')} / {campaign_info.get('name', '')}",
            "start_date": campaign_info.get("start_date", ""),
            "end_date": campaign_info.get("end_date", ""),
            "responsible": campaign_info.get("responsible", "Veterinary Service"),
            "vaccines_used": ", ".join(b.get("vaccine", "") for b in batch_inputs if b.get("vaccine")) or "—",
        },
        "species_rows": species_results(normalized_species, basis=basis),
        "coverage_basis_text": "target population" if basis == "target" else "animals presented",
        "coverage_formula": (
            "vaccinated / target population x 100" if basis == "target" else "vaccinated / animals presented x 100"
        ),
        "balance": balance,
        "balance_explanation": data.get("balance_explanation", ""),
        "operations": {
            "farms_visited": f"{len(raw_holders)} farmers / holdings reached",
            "sessions_teams": campaign_info.get("clinic_name", " Veterinary Clinic Team"),
            "cold_chain": "Vaccines kept at 2-8 C in cool boxes with ice packs.",
        },
        "issues": pad(data.get("issues") or [], 3, {"issue": "", "action": "", "responsible": ""}),
        "holders": holders,
        "conclusion": f"Campaign status: {campaign_info.get('status_display', campaign_info.get('status', 'open'))}.",
        "annexes": {"annex1": True, "batch_record": True, "registers": True, "other": ""},
        "prepared_by": campaign_info.get("responsible", "Responsible Veterinarian"),
    }
    return context, len(raw_holders)


@require_http_methods(["GET"])
def sample_report_view(request):
    basis = request.GET.get("basis", "target")
    if basis not in ("target", "presented"):
        basis = "target"
    context = build_context(coverage_basis=basis)
    if request.GET.get("format") == "html":
        return render(request, "reports/campaign_report.html", context)
    return render_pdf(request, "reports/campaign_report.html", context, filename="sample-campaign-report.pdf")


@require_http_methods(["GET", "POST"])
def campaign_report_view(request, campaign_id):
    """Fetch totals and Annex 1 holder list from the Vet service via Consul, render Arabic/English PDF,
    store a copy in reports_db, and return the PDF (or clear 503 error if Vet service is down).
    """
    basis = request.GET.get("basis", "presented")
    if basis not in ("target", "presented"):
        basis = "presented"

    try:
        status_code, vet_data = consul_client.call_service(
            "vet",
            f"api/registry/campaign-report-data/{campaign_id}/",
            headers={"Authorization": f"Bearer {settings.REGISTRY_SERVICE_TOKEN}"},
        )
    except consul_client.ServiceDiscoveryError as exc:
        return JsonResponse(
            {
                "error": "service_unavailable",
                "service": "vet",
                "message": f"Cannot generate report because the Vet service is down or unreachable via Consul: {exc}",
            },
            status=503,
        )

    if status_code == 404:
        return JsonResponse({"error": "not_found", "message": f"Campaign #{campaign_id} not found in Vet service."}, status=404)
    if status_code >= 400 or not isinstance(vet_data, dict):
        return JsonResponse(
            {
                "error": "upstream_error",
                "service": "vet",
                "status_code": status_code,
                "message": "The Vet service returned an unexpected error while fetching campaign data.",
            },
            status=502,
        )

    context, holders_count = _build_context_from_vet_data(vet_data, basis=basis)
    pdf_bytes = render_pdf_bytes("reports/campaign_report.html", context, request=request)

    campaign_info = vet_data.get("campaign") or {}
    stored = StoredReport.objects.create(
        campaign_id=campaign_id,
        campaign_name=str(campaign_info.get("name", f"Campaign {campaign_id}")),
        wilaya=str(campaign_info.get("wilaya", "")),
        coverage_basis=basis,
        holders_count=holders_count,
        report_payload=vet_data,
        pdf_bytes=pdf_bytes,
        generated_by=str(campaign_info.get("responsible", "")),
    )

    fmt = request.GET.get("format", "pdf").lower()
    if fmt == "html":
        return render(request, "reports/campaign_report.html", context)
    if fmt == "json":
        return JsonResponse(
            {
                "stored_report_id": stored.id,
                "campaign_id": stored.campaign_id,
                "campaign_name": stored.campaign_name,
                "wilaya": stored.wilaya,
                "coverage_basis": stored.coverage_basis,
                "holders_count": stored.holders_count,
                "created_at": stored.created_at.isoformat(),
            }
        )

    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="report-campaign-{campaign_id}.pdf"'
    response["X-Stored-Report-Id"] = str(stored.id)
    return response


@require_http_methods(["GET"])
def stored_reports_list_view(request):
    qs = StoredReport.objects.all()
    if request.GET.get("campaign_id", "").isdigit():
        qs = qs.filter(campaign_id=int(request.GET["campaign_id"]))
    return JsonResponse(
        {
            "reports": [
                {
                    "id": r.id,
                    "campaign_id": r.campaign_id,
                    "campaign_name": r.campaign_name,
                    "wilaya": r.wilaya,
                    "coverage_basis": r.coverage_basis,
                    "holders_count": r.holders_count,
                    "generated_by": r.generated_by,
                    "created_at": r.created_at.isoformat(),
                }
                for r in qs
            ]
        }
    )


@require_http_methods(["GET"])
def stored_report_detail_view(request, report_id):
    report = StoredReport.objects.filter(pk=report_id).first()
    if not report:
        return JsonResponse({"error": "Stored report not found."}, status=404)
    if request.GET.get("format") == "json":
        return JsonResponse(
            {
                "id": report.id,
                "campaign_id": report.campaign_id,
                "campaign_name": report.campaign_name,
                "wilaya": report.wilaya,
                "coverage_basis": report.coverage_basis,
                "holders_count": report.holders_count,
                "report_payload": report.report_payload,
                "created_at": report.created_at.isoformat(),
            }
        )
    response = HttpResponse(bytes(report.pdf_bytes), content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="stored-report-{report.id}-campaign-{report.campaign_id}.pdf"'
    return response


@csrf_exempt
@require_http_methods(["POST"])
def enqueue_async_report_view(request, campaign_id):
    """Publish an asynchronous report generation task to RabbitMQ (`reports.pdf_jobs`)."""
    basis = request.GET.get("basis", "presented")
    lang = request.GET.get("lang", "ar")
    payload = {
        "campaign_id": campaign_id,
        "basis": basis,
        "lang": lang,
        "requested_by": request.GET.get("by", "api"),
        "summary": f"Async FP6 & Annex 1 PDF job for Campaign #{campaign_id} ({lang.upper()})",
    }
    pub = amqp_client.publish_event(
        "reports.generate_pdf",
        payload,
        queue_hint=amqp_client.QUEUE_REPORTS_PDF,
    )
    return JsonResponse(
        {
            "queued": True,
            "campaign_id": campaign_id,
            "transport": pub["transport"],
            "queue": amqp_client.QUEUE_REPORTS_PDF,
            "event": pub["event"],
        },
        status=202,
    )

