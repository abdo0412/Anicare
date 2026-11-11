"""Unified ledger implementation bridging Web UI (MockBatch/MockVaccination) and Salim's Vaccination Ledger."""
import re
from datetime import date, timedelta

from django.db import transaction

from vaccination.models import CampaignStock, Vaccination, VaccineBatch
from vaccination.services import ValidationError as LedgerValidationError, record_vaccination

from .models import MockBatch, MockStockOp, MockVaccination


def _sync_from_vaccination_ledger():
    """Ensure any VaccineBatch created via Salim's REST API (/batches) is also present in MockBatch."""
    existing_lots = set(MockBatch.objects.values_list("lot_number", flat=True))
    for vb in VaccineBatch.objects.select_related("campaign"):
        if vb.batch_number not in existing_lots:
            MockBatch.objects.create(
                vaccine_name=vb.batch_number.split("-")[0] if "-" in vb.batch_number else "Vaccine",
                lot_number=vb.batch_number,
                expiration_date=date.today() + timedelta(days=180),
                balance_doses=vb.doses_remaining,
                doses_per_vial=vb.doses_per_vial,
                campaign_id=vb.campaign.campaign_id,
            )


def _status(b):
    if b.expiration_date < date.today():
        return "expired"
    return "low" if b.balance_doses <= b.low_stock_threshold else "ok"


def _batch(b):
    days_left = (b.expiration_date - date.today()).days
    return {
        "id": b.id,
        "vaccine_name": b.vaccine_name,
        "lot_number": b.lot_number,
        "expiration_date": b.expiration_date.isoformat(),
        "days_until_expiry": days_left,
        "expiring_soon": 0 <= days_left <= 30,
        "balance_doses": b.balance_doses,
        "doses_per_vial": b.doses_per_vial,
        "low_stock_threshold": b.low_stock_threshold,
        "status": _status(b),
        "campaign_id": b.campaign_id,
    }


def _vacc(v):
    return {
        "id": v.id,
        "farmer_id": v.farmer_id,
        "animal_id": v.animal_id,
        "campaign_id": v.campaign_id,
        "batch_id": v.batch_id,
        "lot_number": v.batch.lot_number,
        "vaccine_name": v.batch.vaccine_name,
        "vaccination_date": v.vaccination_date.isoformat(),
        "doses_administered": v.doses_administered,
        "next_due_date": v.next_due_date.isoformat() if v.next_due_date else None,
        "status": v.status,
        "veterinarian_id": v.veterinarian_id,
        "notes": v.notes,
    }


def _d(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def dispatch(method, path, params=None, body=None, headers=None):
    params, body, headers = params or {}, body or {}, headers or {}
    path = path.strip("/")
    key = headers.get("Idempotency-Key", "")

    if method == "GET" and path == "batches":
        _sync_from_vaccination_ledger()
        qs = MockBatch.objects.all().order_by("expiration_date")
        if params.get("campaign_id"):
            qs = qs.filter(campaign_id=params["campaign_id"])
        rows = [_batch(b) for b in qs]
        if params.get("status"):
            rows = [r for r in rows if r["status"] == params["status"]]
        if params.get("q"):
            q = params["q"].lower()
            rows = [r for r in rows if q in r["vaccine_name"].lower() or q in r["lot_number"].lower()]
        return 200, {"results": rows}

    m = re.fullmatch(r"batches/(\d+)", path)
    if method == "GET" and m:
        _sync_from_vaccination_ledger()
        b = MockBatch.objects.filter(pk=m.group(1)).first()
        return (200, _batch(b)) if b else (404, {"error": "not_found"})

    m = re.fullmatch(r"batches/(\d+)/(returns|corrections)", path)
    if method == "POST" and m:
        return _stock_op(int(m.group(1)), m.group(2), body, key)

    if method == "POST" and path == "vaccinations":
        return _vaccinate(body, key)

    if method == "GET" and path == "vaccinations":
        qs = MockVaccination.objects.select_related("batch").order_by("-vaccination_date", "-id")
        for field in ("campaign_id", "farmer_id", "status"):
            if params.get(field):
                qs = qs.filter(**{field: params[field]})
        if _d(params.get("date_from")):
            qs = qs.filter(vaccination_date__gte=_d(params["date_from"]))
        if _d(params.get("date_to")):
            qs = qs.filter(vaccination_date__lte=_d(params["date_to"]))
        return 200, {"results": [_vacc(v) for v in qs]}

    return 404, {"error": "not_found"}


@transaction.atomic
def _vaccinate(body, key):
    if not key:
        return 400, {"error": "validation", "errors": {"idempotency_key": ["required"]}}
    previous = MockVaccination.objects.filter(idempotency_key=key).select_related("batch").first()
    if previous:  # replay of the same request: same answer, no second deduction
        return 200, {**_vacc(previous), "batch_balance_after": previous.batch.balance_doses, "replayed": True}
    errors = {}
    for f in ("farmer_id", "animal_id", "batch_id", "vaccination_date", "doses_administered", "veterinarian_id"):
        if body.get(f) in (None, ""):
            errors[f] = ["required"]
    doses = body.get("doses_administered")
    if "doses_administered" not in errors and (not isinstance(doses, int) or doses < 1):
        errors["doses_administered"] = ["must be a positive integer"]
    if errors:
        return 400, {"error": "validation", "errors": errors}
    batch = MockBatch.objects.select_for_update().filter(pk=body["batch_id"]).first()
    vdate = _d(body["vaccination_date"])
    if not batch:
        return 400, {"error": "validation", "errors": {"batch_id": ["unknown batch"]}}
    if not vdate:
        return 400, {"error": "validation", "errors": {"vaccination_date": ["invalid date"]}}
    if batch.expiration_date < vdate:
        return 400, {"error": "validation", "errors": {"batch_id": ["batch expired"]}}
    if doses > batch.balance_doses:
        return 409, {"error": "insufficient_stock", "balance_doses": batch.balance_doses}
    batch.balance_doses -= doses
    batch.save(update_fields=["balance_doses"])
    v = MockVaccination.objects.create(
        idempotency_key=key,
        farmer_id=body["farmer_id"],
        animal_id=body["animal_id"],
        campaign_id=body.get("campaign_id"),
        batch=batch,
        vaccination_date=vdate,
        doses_administered=doses,
        next_due_date=_d(body.get("next_due_date")),
        notes=body.get("notes", ""),
        veterinarian_id=body["veterinarian_id"],
    )

    # Mirror into Salim's CampaignStock / VaccineBatch / Vaccination ledger
    camp_id = body.get("campaign_id") or batch.campaign_id
    if camp_id:
        try:
            with transaction.atomic():
                c_stock, _ = CampaignStock.objects.get_or_create(campaign_id=camp_id)
                vb, _ = VaccineBatch.objects.get_or_create(
                    batch_number=batch.lot_number,
                    defaults={
                        "campaign": c_stock,
                        "vial_count": max(1, (batch.balance_doses + doses) // max(1, batch.doses_per_vial)),
                        "doses_per_vial": max(1, batch.doses_per_vial),
                    },
                )
                record_vaccination(vb.id, int(body["farmer_id"]), str(body["animal_id"]))
        except (LedgerValidationError, Exception):
            pass

    return 201, {**_vacc(v), "batch_balance_after": batch.balance_doses}


@transaction.atomic
def _stock_op(batch_id, kind, body, key):
    if not key:
        return 400, {"error": "validation", "errors": {"idempotency_key": ["required"]}}
    batch = MockBatch.objects.select_for_update().filter(pk=batch_id).first()
    if not batch:
        return 404, {"error": "not_found"}
    previous = MockStockOp.objects.filter(idempotency_key=key).first()
    if previous:
        return 200, {"batch": _batch(batch), "replayed": True}
    reason = (body.get("reason") or "").strip()
    if not reason:
        return 400, {"error": "validation", "errors": {"reason": ["required"]}}
    if kind == "returns":
        vials = body.get("vials")
        if not isinstance(vials, int) or vials < 1:
            return 400, {"error": "validation", "errors": {"vials": ["must be a positive integer"]}}
        delta, label = vials * batch.doses_per_vial, "return"
    else:
        delta, label = body.get("delta_doses"), "correction"
        if not isinstance(delta, int) or delta == 0:
            return 400, {"error": "validation", "errors": {"delta_doses": ["must be a non-zero integer"]}}
    if batch.balance_doses + delta < 0:
        return 409, {"error": "insufficient_stock", "balance_doses": batch.balance_doses}
    batch.balance_doses += delta
    batch.save(update_fields=["balance_doses"])
    MockStockOp.objects.create(idempotency_key=key, batch=batch, kind=label, delta_doses=delta, reason=reason)
    return 201, {"batch": _batch(batch)}
