from django.db import models


class Case(models.Model):
    """Veterinary service request submitted by a farmer (Roadmap Section 6: Requests service)."""

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        IN_REVIEW = "in_review", "In Review"
        SCHEDULED = "scheduled", "Scheduled"
        RESOLVED = "resolved", "Resolved"
        CLOSED = "closed", "Closed"

    class RequestType(models.TextChoices):
        VISIT = "visit", "Farm Visit"
        VACCINATION = "vaccination", "Vaccination Request"
        EMERGENCY = "emergency", "Emergency / Illness"
        CERTIFICATE = "certificate", "Health Certificate"

    farmer_id = models.PositiveBigIntegerField()
    farmer_user_id = models.PositiveBigIntegerField(null=True, blank=True)
    farmer_name = models.CharField(max_length=120, blank=True)
    clinic_id = models.PositiveBigIntegerField(default=1)
    animal_tag = models.CharField(max_length=50, blank=True)
    species = models.CharField(max_length=40, blank=True)
    request_type = models.CharField(max_length=20, choices=RequestType.choices, default=RequestType.VISIT)
    subject = models.CharField(max_length=150)
    description = models.TextField()
    preferred_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Case #{self.pk} - {self.subject} ({self.status})"


class CaseUpdate(models.Model):
    """Status update or message appended to a Case by a veterinarian or farmer."""

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="updates")
    author_user_id = models.PositiveBigIntegerField()
    author_role = models.CharField(max_length=20)
    author_name = models.CharField(max_length=120, blank=True)
    message = models.TextField()
    new_status = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"Update on Case #{self.case_id} by {self.author_role} #{self.author_user_id}"
