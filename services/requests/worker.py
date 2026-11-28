"""RabbitMQ Asynchronous Background Worker for the `requests` microservice.

Consumes `requests.case_sync` messages (`requests.appointment.created`, `requests.appointment.updated`,
`requests.vaccination.recorded`) published by the Vet service via RabbitMQ and synchronizes
veterinary `Case` and `CaseUpdate` records in `requests_db`.
"""
import os
import sys
from datetime import date

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

import amqp_client  # noqa: E402
from cases.models import Case, CaseUpdate  # noqa: E402


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def handle_case_event(routing_key, payload):
    """Synchronize asynchronous veterinary events from RabbitMQ into `requests_db`."""
    farmer_id = int(payload.get("farmer_id") or 1)
    farmer_user_id = payload.get("farmer_user_id")
    farmer_name = (payload.get("farmer_name") or f"Farmer #{farmer_id}").strip()
    clinic_id = int(payload.get("clinic_id") or 1)
    animal_tag = str(payload.get("animal_tag") or "").strip()
    species = str(payload.get("species") or "").strip()
    req_type = str(payload.get("request_type") or "vaccination").lower()
    if req_type not in dict(Case.RequestType.choices):
        req_type = Case.RequestType.VACCINATION

    if routing_key == "requests.appointment.updated":
        case_obj = (
            Case.objects.filter(farmer_id=farmer_id, clinic_id=clinic_id)
            .order_by("-created_at")
            .first()
        )
        new_status = payload.get("new_status") or Case.Status.IN_REVIEW
        if new_status not in dict(Case.Status.choices):
            new_status = Case.Status.IN_REVIEW
        if case_obj:
            case_obj.status = new_status
            case_obj.save(update_fields=["status", "updated_at"])
            CaseUpdate.objects.create(
                case=case_obj,
                author_user_id=int(payload.get("author_user_id") or 1),
                author_role=payload.get("author_role") or "veterinarian",
                author_name=payload.get("author_name") or "Veterinarian",
                message=payload.get("message") or f"Appointment status updated via RabbitMQ ({new_status})",
                new_status=new_status,
            )
            print(f"[requests-worker] updated Case #{case_obj.id} -> {new_status}", flush=True)
            return case_obj

    subject = (payload.get("subject") or f"Async {req_type.title()} Request — {farmer_name}").strip()
    description = (payload.get("description") or payload.get("reason") or payload.get("summary") or subject).strip()
    status_val = payload.get("status") or Case.Status.OPEN
    if status_val not in dict(Case.Status.choices):
        status_val = Case.Status.OPEN

    case_obj = Case.objects.create(
        farmer_id=farmer_id,
        farmer_user_id=farmer_user_id if isinstance(farmer_user_id, int) else None,
        farmer_name=farmer_name,
        clinic_id=clinic_id,
        animal_tag=animal_tag,
        species=species,
        request_type=req_type,
        subject=subject[:180],
        description=description,
        preferred_date=_parse_date(payload.get("preferred_date")),
        status=status_val,
    )
    CaseUpdate.objects.create(
        case=case_obj,
        author_user_id=int(payload.get("author_user_id") or farmer_id),
        author_role=payload.get("author_role") or "farmer",
        author_name=payload.get("author_name") or farmer_name,
        message=f"[RabbitMQ:{routing_key}] {description}",
        new_status=status_val,
    )
    print(f"[requests-worker] created Case #{case_obj.id} from {routing_key}", flush=True)
    return case_obj


if __name__ == "__main__":
    if "--once" in sys.argv:
        print("[requests-worker] single check ready.", flush=True)
        sys.exit(0)
    amqp_client.consume_forever(amqp_client.QUEUE_REQUESTS_SYNC, handle_case_event)
