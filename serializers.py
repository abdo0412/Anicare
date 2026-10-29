from rest_framework import serializers

from .models import Animal, Campaign, Clinic, Farmer
from .permissions import is_admin
from .scope import farmers_for


class ClinicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clinic
        fields = ["id", "name", "wilaya", "address", "phone"]


class FarmerSerializer(serializers.ModelSerializer):
    animal_count = serializers.IntegerField(read_only=True)
    clinic = serializers.PrimaryKeyRelatedField(queryset=Clinic.objects.all(), required=False)

    class Meta:
        model = Farmer
        fields = ["id", "full_name", "phone", "email", "wilaya", "address", "clinic", "is_active",
                  "registered_at", "animal_count"]
        read_only_fields = ["registered_at"]


class AnimalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Animal
        fields = ["id", "farmer", "tag_number", "species", "breed", "birth_date"]

    def validate_farmer(self, farmer):
        # Same message for "does not exist" and "not yours": do not reveal other clinics' farmers.
        if not farmers_for(self.context["request"].user).filter(pk=farmer.pk).exists():
            raise serializers.ValidationError("Agriculteur introuvable.")
        return farmer

    def validate(self, data):
        farmer = data.get("farmer") or getattr(self.instance, "farmer", None)
        tag = data.get("tag_number") or getattr(self.instance, "tag_number", None)
        clash = Animal.objects.filter(farmer=farmer, tag_number=tag)
        if self.instance:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError({"tag_number": "Ce numéro existe déjà pour cet agriculteur."})
        return data


class CampaignSerializer(serializers.ModelSerializer):
    clinic = serializers.PrimaryKeyRelatedField(queryset=Clinic.objects.all(), required=False, allow_null=True)

    class Meta:
        model = Campaign
        fields = ["id", "name", "target_species", "start_date", "end_date", "location", "status", "clinic"]

    def validate(self, data):
        start = data.get("start_date") or getattr(self.instance, "start_date", None)
        end = data.get("end_date") or getattr(self.instance, "end_date", None)
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "La date de fin doit suivre la date de début."})
        return data
