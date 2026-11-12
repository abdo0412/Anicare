"""Who may see what. Used by BOTH the REST API and the vet pages so the rules live in one place."""
from .models import Animal, Campaign, Census, CensusLine, Farmer
from .permissions import is_admin, vet_clinic


def farmers_for(user):
    if is_admin(user):
        return Farmer.objects.all()
    clinic = vet_clinic(user)
    return Farmer.objects.filter(clinic=clinic) if clinic else Farmer.objects.none()


def animals_for(user):
    return Animal.objects.filter(farmer__in=farmers_for(user))


def censuses_for(user):
    return Census.objects.filter(farmer__in=farmers_for(user))


def census_lines_for(user):
    return CensusLine.objects.filter(census__farmer__in=farmers_for(user))


def campaigns_for(user):
    # Campaigns are shared reference data: every veterinarian can read them.
    if is_admin(user) or vet_clinic(user):
        return Campaign.objects.all()
    return Campaign.objects.none()


def can_edit_campaign(user, campaign):
    if is_admin(user):
        return True
    clinic = vet_clinic(user)
    return bool(clinic and campaign.clinic_id == clinic.id)
