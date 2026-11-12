from rest_framework import serializers

from .models import Animal, Campaign, Census, CensusLine, Clinic, Farmer
from .scope import censuses_for, farmers_for


class ClinicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Clinic
        fields = ["id", "name", "wilaya", "address", "phone"]


class FarmerSerializer(serializers.ModelSerializer):
    animal_count = serializers.IntegerField(read_only=True)
    invitation_status = serializers.CharField(read_only=True)
    clinic = serializers.PrimaryKeyRelatedField(queryset=Clinic.objects.all(), required=False)

    class Meta:
        model = Farmer
        fields = [
            "id",
            "full_name",
            "phone",
            "email",
            "wilaya",
            "address",
            "clinic",
            "is_active",
            "accounts_user_id",
            "invitation_status",
            "registered_at",
            "animal_count",
        ]
        read_only_fields = ["registered_at", "invitation_status"]


class AnimalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Animal
        fields = ["id", "farmer", "tag_number", "species", "breed", "birth_date"]

    def validate_farmer(self, farmer):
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


class CensusLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = CensusLine
        fields = ["id", "census", "species", "target_count", "presented_count"]
        extra_kwargs = {"census": {"required": False}}

    def validate_census(self, census):
        req = self.context.get("request")
        if req and census and not censuses_for(req.user).filter(pk=census.pk).exists():
            raise serializers.ValidationError("Recensement introuvable.")
        return census

    def validate(self, data):
        target = data.get("target_count", getattr(self.instance, "target_count", 0))
        presented = data.get("presented_count", getattr(self.instance, "presented_count", 0))
        if presented > target:
            raise serializers.ValidationError(
                {"presented_count": "Le nombre d'animaux présentés ne peut pas dépasser l'effectif total (cible)."}
            )
        return data


class CensusSerializer(serializers.ModelSerializer):
    lines = CensusLineSerializer(many=True, required=False)

    class Meta:
        model = Census
        fields = ["id", "farmer", "campaign", "census_date", "notes", "created_at", "lines"]
        read_only_fields = ["created_at"]

    def validate_farmer(self, farmer):
        if not farmers_for(self.context["request"].user).filter(pk=farmer.pk).exists():
            raise serializers.ValidationError("Agriculteur introuvable.")
        return farmer

    def create(self, validated_data):
        lines_data = validated_data.pop("lines", [])
        census = Census.objects.create(**validated_data)
        for line in lines_data:
            line.pop("census", None)
            CensusLine.objects.create(census=census, **line)
        return census

    def update(self, instance, validated_data):
        lines_data = validated_data.pop("lines", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        instance.save()
        if lines_data is not None:
            instance.lines.all().delete()
            for line in lines_data:
                line.pop("census", None)
                CensusLine.objects.create(census=instance, **line)
        return instance
