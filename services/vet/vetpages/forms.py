import uuid

from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from registry.models import Animal, Campaign, Farmer
from registry.permissions import is_admin
from registry.scope import animals_for, campaigns_for, farmers_for

DATE = forms.DateInput(attrs={"type": "date"})


class FarmerForm(forms.ModelForm):
    class Meta:
        model = Farmer
        fields = ["full_name", "phone", "email", "wilaya", "address", "is_active", "clinic"]

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        if not is_admin(user):  # a veterinarian's farmers always belong to their own clinic
            del self.fields["clinic"]


class AnimalForm(forms.ModelForm):
    class Meta:
        model = Animal
        fields = ["tag_number", "species", "breed", "birth_date"]
        widgets = {"birth_date": DATE}


class CampaignForm(forms.ModelForm):
    class Meta:
        model = Campaign
        fields = ["name", "target_species", "start_date", "end_date", "location", "status", "clinic"]
        widgets = {"start_date": DATE, "end_date": DATE}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        if not is_admin(user):
            del self.fields["clinic"]


class VaccinationForm(forms.Form):
    farmer = forms.ModelChoiceField(queryset=Farmer.objects.none(), label=_("Agriculteur"))
    animal = forms.ModelChoiceField(queryset=Animal.objects.none(), label=_("Animal"))
    campaign = forms.ModelChoiceField(queryset=Campaign.objects.none(), required=False, label=_("Campagne"),
                                      empty_label=_("— Aucune campagne —"))
    batch = forms.ChoiceField(label=_("Lot de vaccin"))
    vaccination_date = forms.DateField(label=_("Date de vaccination"), widget=DATE)
    doses = forms.IntegerField(min_value=1, label=_("Doses administrées"))
    next_due_date = forms.DateField(required=False, label=_("Prochaine vaccination"), widget=DATE)
    notes = forms.CharField(required=False, label=_("Notes"), widget=forms.Textarea(attrs={"rows": 3}), max_length=500)
    submission_id = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, *args, user, batch_choices, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["farmer"].queryset = farmers_for(user).filter(is_active=True)
        self.fields["campaign"].queryset = campaigns_for(user).filter(status=Campaign.Status.ACTIVE)
        self.fields["batch"].choices = [("", _("— Choisir un lot —"))] + batch_choices
        # only list the animals of the chosen farmer (validation is still limited to the user's scope)
        farmer_id = (self.data.get("farmer") if self.is_bound else self.initial.get("farmer")) or None
        animals = animals_for(user)
        self.fields["animal"].queryset = animals.filter(farmer_id=farmer_id) if str(farmer_id or "").isdigit() else animals.none()
        if not self.is_bound:
            self.initial.setdefault("submission_id", uuid.uuid4())
            self.initial.setdefault("vaccination_date", timezone.localdate())

    def clean(self):
        data = super().clean()
        farmer, animal, campaign = data.get("farmer"), data.get("animal"), data.get("campaign")
        vdate, nxt = data.get("vaccination_date"), data.get("next_due_date")
        if farmer and animal and animal.farmer_id != farmer.id:
            self.add_error("animal", _("Cet animal n'appartient pas à cet agriculteur."))
        if vdate and vdate > timezone.localdate():
            self.add_error("vaccination_date", _("La date ne peut pas être dans le futur."))
        if vdate and nxt and nxt <= vdate:
            self.add_error("next_due_date", _("La prochaine vaccination doit suivre la date de vaccination."))
        if campaign and vdate and not (campaign.start_date <= vdate <= campaign.end_date):
            self.add_error("campaign", _("La date est en dehors des dates de la campagne."))
        if campaign and animal and campaign.target_species and campaign.target_species.lower() != animal.species.lower():
            self.add_error("animal", _("Cette campagne cible une autre espèce."))
        return data


class _OpForm(forms.Form):
    reason = forms.CharField(max_length=200, label=_("Motif"))
    submission_id = forms.UUIDField(widget=forms.HiddenInput)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.initial.setdefault("submission_id", uuid.uuid4())


class VialReturnForm(_OpForm):
    vials = forms.IntegerField(min_value=1, label=_("Flacons retournés"))
    field_order = ["vials", "reason", "submission_id"]


class CorrectionForm(_OpForm):
    delta_doses = forms.IntegerField(label=_("Ajustement (doses, + ou −)"))
    field_order = ["delta_doses", "reason", "submission_id"]

    def clean_delta_doses(self):
        value = self.cleaned_data["delta_doses"]
        if value == 0:
            raise forms.ValidationError(_("L'ajustement ne peut pas être nul."))
        return value


class ReportForm(forms.Form):
    campaign = forms.ModelChoiceField(queryset=Campaign.objects.none(), required=False, label=_("Campagne"),
                                      empty_label=_("Toutes"))
    farmer = forms.ModelChoiceField(queryset=Farmer.objects.none(), required=False, label=_("Agriculteur"),
                                    empty_label=_("Tous"))
    date_from = forms.DateField(required=False, label=_("Du"), widget=DATE)
    date_to = forms.DateField(required=False, label=_("Au"), widget=DATE)
    status = forms.RegexField(r"^[A-Za-z_]{0,20}$", required=False, label=_("Statut de vaccination"))

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["campaign"].queryset = campaigns_for(user)
        self.fields["farmer"].queryset = farmers_for(user)

    def clean(self):
        data = super().clean()
        if data.get("date_from") and data.get("date_to") and data["date_to"] < data["date_from"]:
            self.add_error("date_to", _("La date de fin doit suivre la date de début."))
        return data
