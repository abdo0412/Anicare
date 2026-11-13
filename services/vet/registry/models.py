from datetime import date

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

phone_validator = RegexValidator(r"^\+?[0-9 ]{8,15}$", _("Numéro de téléphone invalide."))


class Clinic(models.Model):
    name = models.CharField(_("Nom"), max_length=120)
    wilaya = models.CharField(_("Wilaya"), max_length=60, blank=True)
    address = models.CharField(_("Adresse"), max_length=200, blank=True)
    phone = models.CharField(_("Téléphone"), max_length=20, blank=True, validators=[phone_validator])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class VetProfile(models.Model):
    """Links a Django user to a clinic. A user with a profile is a veterinarian."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="vet_profile")
    clinic = models.ForeignKey(Clinic, on_delete=models.PROTECT, related_name="vets")
    license_number = models.CharField(max_length=40, blank=True)

    def __str__(self):
        return f"Dr {self.user.get_full_name() or self.user.get_username()} ({self.clinic})"


class Farmer(models.Model):
    """Farmer profile in the Vet Registry.

    Supports Invited Farmers (Roadmap Section 6):
    'a veterinarian creates a farmer without an account, linked later to an Accounts user by user id.'
    """
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="farmer_profile",
    )
    accounts_user_id = models.PositiveBigIntegerField(
        _("ID utilisateur Accounts"),
        null=True,
        blank=True,
        unique=True,
    )
    full_name = models.CharField(_("Nom complet"), max_length=120)
    phone = models.CharField(_("Téléphone"), max_length=20, validators=[phone_validator])
    email = models.EmailField(_("E-mail"), blank=True)
    wilaya = models.CharField(_("Wilaya"), max_length=60)
    address = models.CharField(_("Adresse"), max_length=200, blank=True)
    clinic = models.ForeignKey(Clinic, on_delete=models.PROTECT, related_name="farmers", verbose_name=_("Clinique"))
    is_active = models.BooleanField(_("Actif"), default=True)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]

    @property
    def invitation_status(self):
        if self.accounts_user_id or self.user_id:
            return "active"
        return "invited"

    def __str__(self):
        return self.full_name


class Animal(models.Model):
    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="animals")
    tag_number = models.CharField(_("N° d'identification"), max_length=30)
    species = models.CharField(_("Espèce"), max_length=40)
    breed = models.CharField(_("Race"), max_length=60, blank=True)
    birth_date = models.DateField(_("Date de naissance"), null=True, blank=True)

    class Meta:
        ordering = ["tag_number"]
        unique_together = ("farmer", "tag_number")

    def __str__(self):
        return f"{self.species} {self.tag_number}"


class Campaign(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", _("À venir")
        ACTIVE = "active", _("En cours")
        COMPLETED = "completed", _("Terminée")
        CANCELLED = "cancelled", _("Annulée")

    name = models.CharField(_("Nom"), max_length=150)
    target_species = models.CharField(_("Espèce ciblée"), max_length=40, blank=True)
    start_date = models.DateField(_("Début"))
    end_date = models.DateField(_("Fin"))
    location = models.CharField(_("Lieu"), max_length=150, blank=True)
    status = models.CharField(_("Statut"), max_length=10, choices=Status.choices, default=Status.PLANNED)
    clinic = models.ForeignKey(Clinic, on_delete=models.PROTECT, null=True, blank=True, related_name="campaigns",
                               verbose_name=_("Clinique"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-start_date"]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": _("La date de fin doit suivre la date de début.")})

    def __str__(self):
        return self.name


class Census(models.Model):
    """Herd census record for a farmer and campaign."""

    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="censuses")
    campaign = models.ForeignKey(
        Campaign,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="censuses",
    )
    census_date = models.DateField(_("Date du recensement"), default=date.today)
    notes = models.CharField(_("Notes"), max_length=250, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-census_date", "-id"]

    def __str__(self):
        return f"Census #{self.pk} - {self.farmer.full_name} ({self.census_date})"


class CensusLine(models.Model):
    """Species count line inside a Census: target population and animals presented for vaccination."""

    census = models.ForeignKey(Census, on_delete=models.CASCADE, related_name="lines")
    species = models.CharField(_("Espèce"), max_length=40)
    target_count = models.PositiveIntegerField(_("Effectif total (cible)"), default=0)
    presented_count = models.PositiveIntegerField(_("Animaux présentés"), default=0)

    class Meta:
        ordering = ["id"]

    def clean(self):
        if self.presented_count > self.target_count:
            raise ValidationError({"presented_count": _("Presented animals cannot exceed target count.")})

    def __str__(self):
        return f"{self.species}: presented {self.presented_count} / target {self.target_count}"


class RegistrationRequest(models.Model):
    class Role(models.TextChoices):
        VETERINARIAN = "vet", _("Vétérinaire")
        FARMER = "farmer", _("Agriculteur")
        CLINIC = "clinic", _("Clinique")

    class Status(models.TextChoices):
        PENDING = "pending", _("En attente")
        ACTIVE = "active", _("Actif")
        REJECTED = "rejected", _("Rejeté")
        SUSPENDED = "suspended", _("Suspendu")

    username = models.CharField(_("Nom d'utilisateur"), max_length=150, unique=True)
    full_name = models.CharField(_("Nom complet"), max_length=120)
    role = models.CharField(_("Rôle"), max_length=20, choices=Role.choices, default=Role.VETERINARIAN)
    phone = models.CharField(_("Téléphone"), max_length=20, validators=[phone_validator])
    email = models.EmailField(_("E-mail"), blank=True)
    wilaya = models.CharField(_("Wilaya"), max_length=60)
    clinic_name = models.CharField(_("Clinique"), max_length=120, blank=True)
    license_number = models.CharField(_("N° d'agrément vétérinaire"), max_length=40, blank=True)
    specialty = models.CharField(_("Spécialité"), max_length=120, blank=True)
    farm_address = models.CharField(_("Adresse de l'exploitation"), max_length=200, blank=True)
    livestock_species = models.CharField(_("Espèces élevées"), max_length=120, blank=True)
    herd_size = models.PositiveIntegerField(_("Effectif approximatif"), null=True, blank=True)
    certificate_filename = models.CharField(_("Fichier certificat"), max_length=255, blank=True)
    certificate_mime = models.CharField(max_length=100, blank=True)
    certificate_data = models.TextField(_("Scan du certificat"), blank=True)
    password_hash = models.CharField(max_length=256, blank=True)
    status = models.CharField(_("Statut"), max_length=15, choices=Status.choices, default=Status.PENDING)
    rejection_reason = models.CharField(_("Motif du rejet"), max_length=250, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reviewed_registrations",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="registration_record",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.full_name} ({self.get_role_display()} - {self.status})"


class VetAppointment(models.Model):
    """Farmer-initiated request to book a veterinarian visit, vaccination, or emergency consultation."""

    class RequestType(models.TextChoices):
        VACCINATION = "vaccination", _("Demande de vaccination")
        EMERGENCY = "emergency", _("Urgence / Animal malade")
        CHECKUP = "checkup", _("Contrôle sanitaire du cheptel")

    class Status(models.TextChoices):
        PENDING = "pending", _("En attente")
        SCHEDULED = "scheduled", _("Rendez-vous fixé")
        COMPLETED = "completed", _("Terminée")
        CANCELLED = "cancelled", _("Annulée")

    farmer = models.ForeignKey(Farmer, on_delete=models.CASCADE, related_name="appointments")
    clinic = models.ForeignKey(Clinic, on_delete=models.CASCADE, related_name="appointments")
    animal = models.ForeignKey(
        Animal,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="appointments",
    )
    campaign = models.ForeignKey(
        Campaign,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="appointments",
    )
    request_type = models.CharField(
        _("Type de demande"),
        max_length=20,
        choices=RequestType.choices,
        default=RequestType.VACCINATION,
    )
    preferred_date = models.DateField(_("Date souhaitée"))
    reason = models.CharField(_("Motif / Symptômes"), max_length=300)
    status = models.CharField(
        _("Statut"),
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    scheduled_date = models.DateField(_("Date confirmée"), null=True, blank=True)
    vet_notes = models.CharField(_("Réponse du vétérinaire"), max_length=300, blank=True)
    farmer_notified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.farmer.full_name} - {self.get_request_type_display()} ({self.status})"
