from django.db.models import Count
from rest_framework import mixins, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Animal, Campaign, Clinic, Farmer
from .permissions import HasServiceToken, IsVetOrAdmin, is_admin, vet_clinic
from .scope import animals_for, campaigns_for, can_edit_campaign, farmers_for
from .serializers import AnimalSerializer, CampaignSerializer, ClinicSerializer, FarmerSerializer


class _Base(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
            mixins.UpdateModelMixin, viewsets.GenericViewSet):
    """list / retrieve / create / update. No DELETE: records are deactivated or cancelled instead."""
    permission_classes = [IsVetOrAdmin]


class FarmerViewSet(_Base):
    serializer_class = FarmerSerializer
    search_fields = ["full_name", "phone", "email"]

    def get_queryset(self):
        qs = farmers_for(self.request.user).annotate(animal_count=Count("animals"))
        p = self.request.query_params
        if p.get("wilaya"):
            qs = qs.filter(wilaya__iexact=p["wilaya"])
        if p.get("active") in ("0", "1"):
            qs = qs.filter(is_active=p["active"] == "1")
        if p.get("q"):
            q = p["q"]
            qs = qs.filter(full_name__icontains=q) | qs.filter(phone__icontains=q) | qs.filter(email__icontains=q)
        order = p.get("ordering", "full_name")
        return qs.order_by(order if order.lstrip("-") in ("full_name", "registered_at", "wilaya") else "full_name")

    def perform_create(self, serializer):
        clinic = vet_clinic(self.request.user)
        if clinic:
            serializer.save(clinic=clinic)
        elif is_admin(self.request.user) and serializer.validated_data.get("clinic"):
            serializer.save()
        else:
            raise ValidationError({"clinic": "Ce champ est obligatoire."})

    def perform_update(self, serializer):
        if is_admin(self.request.user):
            serializer.save()
        else:  # a veterinarian can never move a farmer to another clinic
            serializer.save(clinic=serializer.instance.clinic)


class AnimalViewSet(_Base):
    serializer_class = AnimalSerializer

    def get_queryset(self):
        qs = animals_for(self.request.user)
        p = self.request.query_params
        if p.get("farmer"):
            qs = qs.filter(farmer_id=p["farmer"])
        if p.get("species"):
            qs = qs.filter(species__iexact=p["species"])
        if p.get("q"):
            qs = qs.filter(tag_number__icontains=p["q"])
        return qs


class CampaignViewSet(_Base):
    serializer_class = CampaignSerializer

    def get_queryset(self):
        qs = campaigns_for(self.request.user)
        p = self.request.query_params
        if p.get("status"):
            qs = qs.filter(status=p["status"])
        if p.get("date_from"):
            qs = qs.filter(end_date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(start_date__lte=p["date_to"])
        if p.get("q"):
            qs = qs.filter(name__icontains=p["q"])
        return qs

    def perform_create(self, serializer):
        clinic = vet_clinic(self.request.user)
        serializer.save(clinic=clinic) if clinic else serializer.save()

    def perform_update(self, serializer):
        if not can_edit_campaign(self.request.user, serializer.instance):
            raise PermissionDenied("Vous ne pouvez pas modifier cette campagne.")
        serializer.save() if is_admin(self.request.user) else serializer.save(clinic=serializer.instance.clinic)


class ClinicViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin,
                    mixins.UpdateModelMixin, viewsets.GenericViewSet):
    serializer_class = ClinicSerializer
    permission_classes = [IsVetOrAdmin]

    def get_queryset(self):
        user = self.request.user
        return Clinic.objects.all() if is_admin(user) else Clinic.objects.filter(pk=vet_clinic(user).pk)

    def _admin_only(self):
        if not is_admin(self.request.user):
            raise PermissionDenied("Réservé aux administrateurs.")

    def perform_create(self, serializer):
        self._admin_only(); serializer.save()

    def perform_update(self, serializer):
        self._admin_only(); serializer.save()


# ---- minimal lookups for the Vet API (service token, NO phone / e-mail / address) -------------
class _Lookup(APIView):
    authentication_classes = []
    permission_classes = [HasServiceToken]
    model = None

    def get(self, request, pk):
        obj = get_object_or_404(self.model, pk=pk)
        return Response(self.payload(obj))


class FarmerLookup(_Lookup):
    model = Farmer

    def payload(self, f):
        return {"id": f.id, "full_name": f.full_name, "wilaya": f.wilaya, "clinic_id": f.clinic_id, "is_active": f.is_active}


class AnimalLookup(_Lookup):
    model = Animal

    def payload(self, a):
        return {"id": a.id, "farmer_id": a.farmer_id, "tag_number": a.tag_number, "species": a.species}


class CampaignLookup(_Lookup):
    model = Campaign

    def payload(self, c):
        return {"id": c.id, "name": c.name, "status": c.status, "target_species": c.target_species,
                "start_date": c.start_date.isoformat(), "end_date": c.end_date.isoformat()}
