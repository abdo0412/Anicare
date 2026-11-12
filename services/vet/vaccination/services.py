from django.apps import apps
from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from .models import CampaignStock, Vaccination, VaccinationCorrection, VaccineBatch, VialReturn


class ValidationError(Exception):
    pass


def ensure_campaign_open(campaign):
    if campaign.status != CampaignStock.Status.OPEN:
        raise ValidationError("The campaign is closed.")


def _check_presented_limit(campaign_stock, farmer_id):
    """Ensure vaccinated count for a farmer in a campaign does not exceed presented_count."""
    if not farmer_id:
        return
    try:
        CensusLine = apps.get_model("registry", "CensusLine")
    except LookupError:
        return

    qs = CensusLine.objects.filter(
        census__farmer_id=farmer_id,
        census__campaign_id=campaign_stock.campaign_id,
    )
    if not qs.exists():
        return

    total_presented = qs.aggregate(total=Sum("presented_count"))["total"] or 0
    existing_vaccs = Vaccination.objects.filter(campaign=campaign_stock, farmer_id=farmer_id)
    correction_sum = (
        VaccinationCorrection.objects.filter(vaccination__in=existing_vaccs).aggregate(total=Sum("dose_delta"))["total"]
        or 0
    )
    effective_vaccinated = existing_vaccs.count() + correction_sum
    if effective_vaccinated >= total_presented:
        raise ValidationError("Vaccinated count cannot exceed animals presented in the census.")


@transaction.atomic
def record_vaccination(batch_id, farmer_id, animal_id):
    try:
        batch = VaccineBatch.objects.select_for_update().select_related("campaign").get(pk=batch_id)
    except VaccineBatch.DoesNotExist as exc:
        raise VaccineBatch.DoesNotExist from exc
    ensure_campaign_open(batch.campaign)
    if batch.doses_remaining < 1:
        raise ValidationError("No doses remain in this batch.")
    _check_presented_limit(batch.campaign, farmer_id)
    try:
        vaccination = Vaccination.objects.create(
            campaign=batch.campaign,
            batch=batch,
            farmer_id=farmer_id,
            animal_id=animal_id,
        )
    except IntegrityError as exc:
        raise ValidationError("This animal already has a vaccination record in this campaign.") from exc
    return vaccination


@transaction.atomic
def correct_vaccination(vaccination_id, dose_delta, reason):
    try:
        vaccination = (
            Vaccination.objects.select_for_update()
            .select_related("campaign", "batch")
            .get(pk=vaccination_id)
        )
        batch = VaccineBatch.objects.select_for_update().get(pk=vaccination.batch_id)
    except (Vaccination.DoesNotExist, VaccineBatch.DoesNotExist) as exc:
        raise Vaccination.DoesNotExist from exc

    ensure_campaign_open(vaccination.campaign)
    if dose_delta not in (-1, 1):
        raise ValidationError("dose_delta must be -1 or 1.")
    if not reason.strip():
        raise ValidationError("A correction reason is required.")

    correction_total = vaccination.corrections.aggregate(total=Sum("dose_delta"))["total"] or 0
    effective_doses = 1 + correction_total
    corrected_doses = effective_doses + dose_delta
    if corrected_doses not in (0, 1):
        raise ValidationError("A vaccination can account for at most one dose.")
    if dose_delta == 1 and batch.doses_remaining < 1:
        raise ValidationError("No doses remain in this batch.")

    correction = VaccinationCorrection.objects.create(
        vaccination=vaccination,
        dose_delta=dose_delta,
        reason=reason.strip(),
    )
    return correction


@transaction.atomic
def close_campaign(campaign_id, returns):
    try:
        campaign = CampaignStock.objects.select_for_update().get(campaign_id=campaign_id)
    except CampaignStock.DoesNotExist as exc:
        raise CampaignStock.DoesNotExist from exc
    ensure_campaign_open(campaign)

    batches = list(campaign.batches.select_for_update().order_by("id"))
    batch_ids = {batch.id for batch in batches}
    if {item["batch_id"] for item in returns} != batch_ids:
        raise ValidationError("Provide exactly one return summary for every campaign batch.")

    for item in returns:
        batch = next(batch for batch in batches if batch.id == item["batch_id"])
        total = sum(item[key] for key in ("empty_vials", "unused_vials", "broken_vials", "lost_vials"))
        if total != batch.vial_count:
            raise ValidationError(
                "Returned vial counts for batch {} must total {}.".format(
                    batch.batch_number, batch.vial_count
                )
            )
        if batch.doses_administered > batch.doses_presented:
            raise ValidationError("Batch {} has more administered doses than presented.".format(batch.batch_number))

    for item in returns:
        batch = next(batch for batch in batches if batch.id == item["batch_id"])
        VialReturn.objects.create(
            batch=batch,
            empty_vials=item["empty_vials"],
            unused_vials=item["unused_vials"],
            broken_vials=item["broken_vials"],
            lost_vials=item["lost_vials"],
        )

    campaign.status = CampaignStock.Status.CLOSED
    campaign.closed_at = timezone.now()
    campaign.save(update_fields=("status", "closed_at"))
    return campaign
