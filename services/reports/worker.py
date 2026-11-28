"""RabbitMQ Asynchronous Background Worker for the `reports` microservice.

Consumes `reports.pdf_jobs` messages (`reports.generate_pdf`) published by the UI / Vet service,
fetches campaign & Annex 1 totals from `vet` via Consul discovery, renders the official A4 PDF
using WeasyPrint, and persists the archive in `reports_db` (`StoredReport`).
"""
import os
import sys

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.conf import settings  # noqa: E402
from django.utils import translation  # noqa: E402

import amqp_client  # noqa: E402
import consul_client  # noqa: E402
from reports.models import StoredReport  # noqa: E402
from reports.pdf import render_pdf_bytes  # noqa: E402
from reports.views import _build_context_from_vet_data  # noqa: E402


def handle_report_job(routing_key, payload):
    """Process a single `reports.generate_pdf` message from RabbitMQ."""
    campaign_id = int(payload.get("campaign_id") or 1)
    basis = payload.get("basis") or "presented"
    lang = (payload.get("lang") or "ar").lower()
    requested_by = payload.get("requested_by") or "RabbitMQ Async Worker"

    status_code, vet_data = consul_client.call_service(
        "vet",
        f"api/registry/campaign-report-data/{campaign_id}/",
        headers={"Authorization": f"Bearer {settings.REGISTRY_SERVICE_TOKEN}"},
    )
    if status_code >= 400 or not isinstance(vet_data, dict):
        raise RuntimeError(f"Vet service returned HTTP {status_code} for campaign #{campaign_id}")

    with translation.override("ar" if lang == "ar" else "en"):
        context, holders_count = _build_context_from_vet_data(vet_data, basis=basis)
        pdf_bytes = render_pdf_bytes("reports/campaign_report.html", context)

    campaign_info = vet_data.get("campaign") or {}
    stored = StoredReport.objects.create(
        campaign_id=campaign_id,
        campaign_name=str(campaign_info.get("name", f"Campaign {campaign_id}")),
        wilaya=str(campaign_info.get("wilaya", "")),
        coverage_basis=basis,
        holders_count=holders_count,
        report_payload=vet_data,
        pdf_bytes=pdf_bytes,
        generated_by=f"{requested_by} (RabbitMQ:{payload.get('event_id', 'job')})",
    )
    print(
        f"[reports-worker] generated & archived StoredReport #{stored.id} for campaign #{campaign_id} ({len(pdf_bytes)} bytes)",
        flush=True,
    )
    return stored


if __name__ == "__main__":
    if "--once" in sys.argv:
        print("[reports-worker] single check ready.", flush=True)
        sys.exit(0)
    amqp_client.consume_forever(amqp_client.QUEUE_REPORTS_PDF, handle_report_job)
