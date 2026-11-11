from django.conf import settings
from django.db import models


class AccountProfile(models.Model):
    """UML Section 4.1: Identity & Account Status (invited, pending, active, suspended) and Roles (ADMIN, VET, FARMER)."""

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Administrator"
        VET = "VET", "Veterinarian"
        FARMER = "FARMER", "Farmer"

    class Status(models.TextChoices):
        INVITED = "invited", "Invited"
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="account_profile",
    )
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.VET)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    full_name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=25, blank=True)
    wilaya = models.CharField(max_length=60, blank=True)
    clinic_id = models.PositiveIntegerField(null=True, blank=True)
    license_number = models.CharField(max_length=50, blank=True)
    rejection_reason = models.CharField(max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} ({self.role} - {self.status})"
