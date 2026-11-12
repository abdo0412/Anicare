import hmac

from django.conf import settings
from rest_framework.permissions import BasePermission


def is_admin(user):
    return bool(user and user.is_authenticated and (user.is_superuser or user.is_staff))


def vet_clinic(user):
    """The clinic of a veterinarian, or None for everyone else."""
    if not (user and user.is_authenticated):
        return None
    profile = getattr(user, "vet_profile", None)
    return profile.clinic if profile else None


def is_vet_or_admin(user):
    return is_admin(user) or vet_clinic(user) is not None


def farmer_for_user(user):
    """The Farmer profile linked to a user, or None."""
    if not (user and user.is_authenticated):
        return None
    return getattr(user, "farmer_profile", None)


def is_farmer(user):
    return farmer_for_user(user) is not None


class IsVetOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_vet_or_admin(request.user)


class HasServiceToken(BasePermission):
    """Service-to-service access for the Vet API (Authorization: Bearer <REGISTRY_SERVICE_TOKEN>)."""

    def has_permission(self, request, view):
        expected = settings.REGISTRY_SERVICE_TOKEN
        header = request.headers.get("Authorization", "")
        if not expected or not header.startswith("Bearer "):
            return False
        return hmac.compare_digest(header[7:], expected)
