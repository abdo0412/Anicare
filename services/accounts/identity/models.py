from django.conf import settings
from django.db import models


class AccountProfile(models.Model):
    """Accounts service user identity profile (Shaima - Section 5 of Roadmap v2).

    Roles: administrator, veterinarian, farmer
    Statuses: invited, pending, active, suspended
    """

    class Role(models.TextChoices):
        ADMINISTRATOR = "administrator", "Administrator"
        VETERINARIAN = "veterinarian", "Veterinarian"
        FARMER = "farmer", "Farmer"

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
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.VETERINARIAN)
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

    def save(self, *args, **kwargs):
        role_map = {
            "ADMIN": self.Role.ADMINISTRATOR,
            "ADMINISTRATOR": self.Role.ADMINISTRATOR,
            "administrator": self.Role.ADMINISTRATOR,
            "VET": self.Role.VETERINARIAN,
            "VETERINARIAN": self.Role.VETERINARIAN,
            "veterinarian": self.Role.VETERINARIAN,
            "FARMER": self.Role.FARMER,
            "farmer": self.Role.FARMER,
        }
        self.role = role_map.get(str(self.role).strip(), self.role)
        self.status = str(self.status).strip().lower()
        super().save(*args, **kwargs)
        # Keep Django User.is_active synchronized with AccountProfile.status
        should_be_active = self.status == self.Status.ACTIVE
        if self.user_id and self.user.is_active != should_be_active:
            self.user.is_active = should_be_active
            self.user.save(update_fields=["is_active"])

    def __str__(self):
        return f"{self.user.username} ({self.role} - {self.status})"
