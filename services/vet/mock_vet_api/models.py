from django.db import models


class MockBatch(models.Model):
    vaccine_name = models.CharField(max_length=120)
    lot_number = models.CharField(max_length=60, unique=True)
    expiration_date = models.DateField()
    balance_doses = models.IntegerField(default=0)
    doses_per_vial = models.PositiveIntegerField(default=10)
    low_stock_threshold = models.PositiveIntegerField(default=20)
    campaign_id = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ["expiration_date"]

    def __str__(self):
        return f"{self.vaccine_name} ({self.lot_number})"


class MockVaccination(models.Model):
    idempotency_key = models.CharField(max_length=64, unique=True)
    farmer_id = models.IntegerField()
    animal_id = models.IntegerField()
    campaign_id = models.IntegerField(null=True, blank=True)
    batch = models.ForeignKey(MockBatch, on_delete=models.PROTECT, related_name="vaccinations")
    vaccination_date = models.DateField()
    doses_administered = models.PositiveIntegerField(default=1)
    next_due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, default="completed")
    veterinarian_id = models.IntegerField()
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)


class MockStockOp(models.Model):
    idempotency_key = models.CharField(max_length=64, unique=True)
    batch = models.ForeignKey(MockBatch, on_delete=models.CASCADE, related_name="stock_ops")
    kind = models.CharField(max_length=20)
    delta_doses = models.IntegerField()
    reason = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)
