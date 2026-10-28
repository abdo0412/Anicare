from django.db import models
from django.db.models import Q, Sum


class CampaignStock(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"

    campaign_id = models.PositiveBigIntegerField(unique=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return str(self.campaign_id)


class VaccineBatch(models.Model):
    campaign = models.ForeignKey(CampaignStock, on_delete=models.PROTECT, related_name="batches")
    batch_number = models.CharField(max_length=100, unique=True)
    vial_count = models.PositiveIntegerField()
    doses_per_vial = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(vial_count__gt=0), name="vaccine_batch_vial_count_positive"),
            models.CheckConstraint(condition=Q(doses_per_vial__gt=0), name="vaccine_batch_doses_per_vial_positive"),
        ]

    @property
    def doses_presented(self):
        return self.vial_count * self.doses_per_vial

    @property
    def doses_administered(self):
        correction_total = VaccinationCorrection.objects.filter(
            vaccination__batch=self
        ).aggregate(total=Sum("dose_delta"))["total"] or 0
        return self.vaccinations.count() + correction_total

    @property
    def doses_remaining(self):
        return self.doses_presented - self.doses_administered

    def __str__(self):
        return self.batch_number


class Vaccination(models.Model):
    campaign = models.ForeignKey(CampaignStock, on_delete=models.PROTECT, related_name="vaccinations")
    batch = models.ForeignKey(VaccineBatch, on_delete=models.PROTECT, related_name="vaccinations")
    farmer_id = models.PositiveBigIntegerField(null=True, blank=True)
    animal_id = models.CharField(max_length=100)
    vaccinated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("campaign", "animal_id"),
                name="one_vaccination_per_animal_per_campaign",
            )
        ]


class VaccinationCorrection(models.Model):
    vaccination = models.ForeignKey(Vaccination, on_delete=models.PROTECT, related_name="corrections")
    dose_delta = models.SmallIntegerField()
    reason = models.CharField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(dose_delta=-1) | Q(dose_delta=1),
                name="vaccination_correction_is_one_dose",
            )
        ]


class VialReturn(models.Model):
    batch = models.OneToOneField(VaccineBatch, on_delete=models.PROTECT, related_name="vial_return")
    empty_vials = models.PositiveIntegerField(default=0)
    unused_vials = models.PositiveIntegerField(default=0)
    broken_vials = models.PositiveIntegerField(default=0)
    lost_vials = models.PositiveIntegerField(default=0)
    recorded_at = models.DateTimeField(auto_now_add=True)

    @property
    def total_vials(self):
        return self.empty_vials + self.unused_vials + self.broken_vials + self.lost_vials
