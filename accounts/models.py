from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _


class User(AbstractUser):
    """Single user model for the whole project. The role decides what a user can see."""

    class Role(models.TextChoices):
        VET = "vet", _("Vétérinaire")
        FARMER = "farmer", _("Éleveur")

    role = models.CharField(max_length=10, choices=Role.choices, blank=True)
    phone = models.CharField(max_length=20, blank=True)

    @property
    def is_vet(self):
        return self.role == self.Role.VET

    @property
    def is_farmer(self):
        return self.role == self.Role.FARMER
