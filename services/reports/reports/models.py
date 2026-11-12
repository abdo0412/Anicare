from django.db import models


class StoredReport(models.Model):
    """Stores a generated copy of a campaign report in the Report service's own database.

    Roadmap Section 3 (Ilyes):
    'it receives a campaign id, fetches the totals and the holder list from the Vet service
    (found through Consul), renders the Arabic report with Annex 1, stores a copy in its own
    reports database and returns the PDF.'
    """

    campaign_id = models.PositiveBigIntegerField()
    campaign_name = models.CharField(max_length=150, blank=True)
    wilaya = models.CharField(max_length=80, blank=True)
    coverage_basis = models.CharField(max_length=20, default="presented")
    holders_count = models.PositiveIntegerField(default=0)
    report_payload = models.JSONField(default=dict)
    pdf_bytes = models.BinaryField()
    generated_by = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Report #{self.pk} for Campaign #{self.campaign_id} ({self.created_at:%Y-%m-%d %H:%M})"
