import json

from datetime import date, timedelta

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from mock_vet_api.models import MockBatch, MockVaccination
from .models import CampaignStock, Vaccination, VaccineBatch, VialReturn
from .services import (
    ValidationError,
    close_campaign,
    correct_vaccination,
    record_vaccination,
)


def _body(request):
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValidationError("Request body must contain valid JSON.")
    if not isinstance(data, dict):
        raise ValidationError("Request body must be a JSON object.")
    return data


def _required(data, key):
    if key not in data:
        raise ValidationError("Missing required field: {}.".format(key))
    return data[key]


def _positive_integer(data, key):
    value = _required(data, key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValidationError("{} must be a positive integer.".format(key))
    return value


def _nonnegative_integer(data, key):
    value = _required(data, key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValidationError("{} must be a non-negative integer.".format(key))
    return value


def _query_positive_integer(request, key):
    value = request.GET.get(key)
    if value is None:
        return None
    try:
        result = int(value)
    except ValueError as exc:
        raise ValidationError("{} must be a positive integer.".format(key)) from exc
    if result < 1:
        raise ValidationError("{} must be a positive integer.".format(key))
    return result


def _error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def _batch_json(batch):
    return {
        "id": batch.id,
        "campaign_id": batch.campaign.campaign_id,
        "batch_number": batch.batch_number,
        "vial_count": batch.vial_count,
        "doses_per_vial": batch.doses_per_vial,
        "doses_presented": batch.doses_presented,
        "doses_administered": batch.doses_administered,
        "doses_remaining": batch.doses_remaining,
    }


def _return_json(vial_return):
    return {
        "batch_id": vial_return.batch_id,
        "empty_vials": vial_return.empty_vials,
        "unused_vials": vial_return.unused_vials,
        "broken_vials": vial_return.broken_vials,
        "lost_vials": vial_return.lost_vials,
        "total_vials": vial_return.total_vials,
    }


def _campaign_json(campaign):
    return {
        "campaign_id": campaign.campaign_id,
        "status": campaign.status,
        "batches": [_batch_json(batch) for batch in campaign.batches.order_by("id")],
        "returns": [
            _return_json(item)
            for item in VialReturn.objects.filter(batch__campaign=campaign).select_related("batch")
        ],
    }


@require_http_methods(["GET"])
def campaigns(request):
    return JsonResponse(
        {"campaigns": [_campaign_json(item) for item in CampaignStock.objects.order_by("campaign_id")]}
    )


@require_http_methods(["GET"])
def campaign_detail(request, campaign_id):
    try:
        campaign = CampaignStock.objects.get(campaign_id=campaign_id)
    except (CampaignStock.DoesNotExist, DjangoValidationError, ValueError):
        return _error("Campaign not found.", status=404)
    return JsonResponse(_campaign_json(campaign))


@csrf_exempt
@require_http_methods(["GET", "POST"])
def batches(request):
    if request.method == "GET":
        queryset = VaccineBatch.objects.select_related("campaign").order_by("id")
        try:
            campaign_id = _query_positive_integer(request, "campaign_id")
        except ValidationError as exc:
            return _error(str(exc))
        if campaign_id:
            queryset = queryset.filter(campaign__campaign_id=campaign_id)
        return JsonResponse({"batches": [_batch_json(batch) for batch in queryset]})

    try:
        data = _body(request)
        campaign_id = _positive_integer(data, "campaign_id")
        batch_number = _required(data, "batch_number")
        if not isinstance(batch_number, str) or not batch_number.strip():
            raise ValidationError("batch_number must be a non-empty string.")
        if len(batch_number.strip()) > 100:
            raise ValidationError("batch_number must be 100 characters or fewer.")
        vial_count = _positive_integer(data, "vial_count")
        doses_per_vial = _positive_integer(data, "doses_per_vial")
        campaign, _ = CampaignStock.objects.get_or_create(campaign_id=campaign_id)
        if campaign.status != CampaignStock.Status.OPEN:
            raise ValidationError("Cannot add a batch to a closed campaign.")
        batch = VaccineBatch.objects.create(
            campaign=campaign,
            batch_number=batch_number.strip(),
            vial_count=vial_count,
            doses_per_vial=doses_per_vial,
        )
        MockBatch.objects.update_or_create(
            lot_number=batch.batch_number,
            defaults={
                "vaccine_name": batch.batch_number.split("-")[0] if "-" in batch.batch_number else "Vaccine",
                "expiration_date": date.today() + timedelta(days=180),
                "balance_doses": batch.doses_remaining,
                "doses_per_vial": batch.doses_per_vial,
                "campaign_id": campaign.campaign_id,
            },
        )
        return JsonResponse(_batch_json(batch), status=201)
    except IntegrityError:
        return _error("A batch with this batch_number already exists.")
    except DjangoValidationError as exc:
        return _error(str(exc))
    except ValidationError as exc:
        return _error(str(exc))


@require_http_methods(["GET"])
def batch_detail(request, batch_id):
    try:
        batch = VaccineBatch.objects.select_related("campaign").get(pk=batch_id)
    except (VaccineBatch.DoesNotExist, DjangoValidationError, ValueError):
        return _error("Batch not found.", status=404)
    return JsonResponse(_batch_json(batch))


@csrf_exempt
@require_http_methods(["GET", "POST"])
def vaccinations(request):
    if request.method == "GET":
        queryset = Vaccination.objects.select_related("batch", "campaign").order_by("id")
        try:
            batch_id = _query_positive_integer(request, "batch_id")
            campaign_id = _query_positive_integer(request, "campaign_id")
        except ValidationError as exc:
            return _error(str(exc))
        if batch_id:
            queryset = queryset.filter(batch_id=batch_id)
        if campaign_id:
            queryset = queryset.filter(campaign__campaign_id=campaign_id)
        return JsonResponse(
            {
                "vaccinations": [
                    {
                        "id": item.id,
                        "campaign_id": item.campaign.campaign_id,
                        "batch_id": item.batch_id,
                        "farmer_id": item.farmer_id,
                        "animal_id": item.animal_id,
                        "vaccinated_at": item.vaccinated_at.isoformat(),
                        "effective_doses": 1 + sum(
                            correction.dose_delta for correction in item.corrections.all()
                        ),
                        "corrections": [
                            {
                                "dose_delta": correction.dose_delta,
                                "reason": correction.reason,
                                "created_at": correction.created_at.isoformat(),
                            }
                            for correction in item.corrections.all()
                        ],
                    }
                    for item in queryset
                ]
            }
        )

    try:
        data = _body(request)
        batch_id = _positive_integer(data, "batch_id")
        farmer_id = _positive_integer(data, "farmer_id")
        animal_id = _required(data, "animal_id")
        if not isinstance(animal_id, str) or not animal_id.strip():
            raise ValidationError("animal_id must be a non-empty string.")
        if len(animal_id.strip()) > 100:
            raise ValidationError("animal_id must be 100 characters or fewer.")
        vaccination = record_vaccination(batch_id, farmer_id, animal_id.strip())
        mock_batch = MockBatch.objects.filter(lot_number=vaccination.batch.batch_number).first()
        if mock_batch:
            mock_batch.balance_doses = vaccination.batch.doses_remaining
            mock_batch.save(update_fields=["balance_doses"])
            if str(vaccination.animal_id).isdigit():
                MockVaccination.objects.get_or_create(
                    idempotency_key=f"api-vacc-{vaccination.id}",
                    defaults={
                        "farmer_id": vaccination.farmer_id,
                        "animal_id": int(vaccination.animal_id),
                        "campaign_id": vaccination.campaign.campaign_id,
                        "batch": mock_batch,
                        "vaccination_date": vaccination.vaccinated_at.date(),
                        "doses_administered": 1,
                        "veterinarian_id": 1,
                    },
                )
        return JsonResponse(
            {
                "id": vaccination.id,
                "campaign_id": vaccination.campaign.campaign_id,
                "batch_id": vaccination.batch_id,
                "farmer_id": vaccination.farmer_id,
                "animal_id": vaccination.animal_id,
                "doses_remaining": vaccination.batch.doses_remaining,
            },
            status=201,
        )
    except VaccineBatch.DoesNotExist:
        return _error("Batch not found.", status=404)
    except ValidationError as exc:
        return _error(str(exc))


@csrf_exempt
@require_http_methods(["POST"])
def vaccination_corrections(request, vaccination_id):
    try:
        data = _body(request)
        delta = _required(data, "dose_delta")
        if isinstance(delta, bool) or not isinstance(delta, int):
            raise ValidationError("dose_delta must be -1 or 1.")
        reason = _required(data, "reason")
        if not isinstance(reason, str):
            raise ValidationError("reason must be a string.")
        if len(reason.strip()) > 500:
            raise ValidationError("reason must be 500 characters or fewer.")
        correction = correct_vaccination(vaccination_id, delta, reason)
        return JsonResponse(
            {
                "id": correction.id,
                "vaccination_id": correction.vaccination_id,
                "dose_delta": correction.dose_delta,
                "reason": correction.reason,
                "doses_remaining": correction.vaccination.batch.doses_remaining,
            },
            status=201,
        )
    except Vaccination.DoesNotExist:
        return _error("Vaccination not found.", status=404)
    except ValidationError as exc:
        return _error(str(exc))


@csrf_exempt
@require_http_methods(["POST"])
def close_campaign_view(request, campaign_id):
    try:
        data = _body(request)
        raw_returns = _required(data, "returns")
        if not isinstance(raw_returns, list):
            raise ValidationError("returns must be a JSON array.")
        returns = []
        for item in raw_returns:
            if not isinstance(item, dict):
                raise ValidationError("Each returns item must be a JSON object.")
            normalized = {"batch_id": _positive_integer(item, "batch_id")}
            for key in ("empty_vials", "unused_vials", "broken_vials", "lost_vials"):
                normalized[key] = _nonnegative_integer(item, key)
            if any(entry["batch_id"] == normalized["batch_id"] for entry in returns):
                raise ValidationError("Each batch may have only one return summary.")
            returns.append(normalized)
        campaign = close_campaign(campaign_id, returns)
        return JsonResponse(_campaign_json(campaign))
    except CampaignStock.DoesNotExist:
        return _error("Campaign not found.", status=404)
    except ValidationError as exc:
        return _error(str(exc))
