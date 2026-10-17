from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from django.db.models.functions import Coalesce


class VaccineBatch(models.Model):
    veterinarian = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="batches",
        limit_choices_to={"role": "vet"},
    )
    vaccine = models.CharField(max_length=120)
    batch_number = models.CharField(max_length=60)
    vials_received = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    doses_per_vial = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    received_date = models.DateField()
    campaign = models.CharField(max_length=120, blank=True)

    class Meta:
        unique_together = ("veterinarian", "batch_number")
        ordering = ["-received_date"]

    def __str__(self):
        return f"{self.vaccine} - {self.batch_number}"

    # ---- Derived values: always computed, never stored ----
    @property
    def doses_received(self):
        return self.vials_received * self.doses_per_vial

    @property
    def doses_used(self):
        # Comes from Member C's VaccinationEvent (related_name="vaccination_events").
        # Until that model exists, we return 0 so nothing breaks.
        events = getattr(self, "vaccination_events", None)
        if events is None:
            return 0
        return events.aggregate(total=Coalesce(Sum("head_count"), 0))["total"]

    def _returned(self, field):
        return self.returns.aggregate(total=Coalesce(Sum(field), 0))["total"]

    @property
    def vials_empty_returned(self):
        return self._returned("empty_vials")

    @property
    def vials_unused_returned(self):
        return self._returned("unused_vials")

    @property
    def vials_broken_lost(self):
        return self._returned("broken_or_lost_vials")

    @property
    def remaining_doses(self):
        out = (self.vials_unused_returned + self.vials_broken_lost) * self.doses_per_vial
        return self.doses_received - self.doses_used - out

    @property
    def expected_empty_vials(self):
        # Ceiling division: a partly used vial still comes back empty.
        return -(-self.doses_used // self.doses_per_vial)

    @property
    def discrepancy(self):
        """Positive = empty vials missing. Zero = everything adds up."""
        return self.expected_empty_vials - self.vials_empty_returned

    def can_vaccinate(self, head_count):
        return 0 < head_count <= self.remaining_doses


class VialReturn(models.Model):
    batch = models.ForeignKey(
        VaccineBatch, on_delete=models.PROTECT, related_name="returns"
    )
    empty_vials = models.PositiveIntegerField(default=0)
    unused_vials = models.PositiveIntegerField(default=0)
    broken_or_lost_vials = models.PositiveIntegerField(default=0)
    return_date = models.DateField()
    record_number = models.CharField(max_length=60, blank=True)  # numéro du PV

    def __str__(self):
        return f"Return {self.record_number or self.pk} - {self.batch}"