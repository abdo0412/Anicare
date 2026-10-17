from django import forms
from django.core.exceptions import ValidationError

from .models import VaccineBatch, VialReturn


class DateInput(forms.DateInput):
    input_type = "date"

    def __init__(self, **kwargs):
        kwargs.setdefault("format", "%Y-%m-%d")
        super().__init__(**kwargs)


class VaccineBatchForm(forms.ModelForm):
    class Meta:
        model = VaccineBatch
        fields = [
            "vaccine", "batch_number", "vials_received",
            "doses_per_vial", "received_date", "campaign",
        ]
        widgets = {"received_date": DateInput()}

    def __init__(self, *args, vet=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.vet = vet

    def clean_batch_number(self):
        number = self.cleaned_data["batch_number"]
        if VaccineBatch.objects.filter(
            veterinarian=self.vet, batch_number=number
        ).exists():
            raise ValidationError("You already have a batch with this number.")
        return number


class VialReturnForm(forms.ModelForm):
    class Meta:
        model = VialReturn
        fields = [
            "empty_vials", "unused_vials", "broken_or_lost_vials",
            "return_date", "record_number",
        ]
        widgets = {"return_date": DateInput()}

    def __init__(self, *args, batch=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.batch = batch

    def clean(self):
        data = super().clean()
        unused = data.get("unused_vials") or 0
        broken = data.get("broken_or_lost_vials") or 0
        leaving = (unused + broken) * self.batch.doses_per_vial
        if leaving > self.batch.remaining_doses:
            raise ValidationError(
                "These returns are more than the doses remaining in this batch."
            )
        return data