from django.contrib.auth import get_user_model
from django.db.models import Count
from rest_framework import mixins, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from mock_vet_api.models import MockBatch, MockVaccination
from vaccination.models import CampaignStock, Vaccination, VaccineBatch, VialReturn

from .models import Animal, Campaign, Census, CensusLine, Clinic, Farmer
from .permissions import HasServiceToken, IsVetOrAdmin, is_admin, is_farmer, is_vet_or_admin, vet_clinic
from .scope import animals_for, campaigns_for, can_edit_campaign, census_lines_for, censuses_for, farmers_for
from .serializers import (
    AnimalSerializer,
    CampaignSerializer,
    CensusLineSerializer,
    CensusSerializer,
    ClinicSerializer,
    FarmerSerializer,
)

User = get_user_model()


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
        if p.get("invited") == "1":
            qs = qs.filter(accounts_user_id__isnull=True, user__isnull=True)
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


class LinkInvitedFarmerAccountView(APIView):
    """POST /api/registry/farmers/<pk>/link-account/"""
    permission_classes = [IsVetOrAdmin]

    def post(self, request, pk):
        farmer = get_object_or_404(farmers_for(request.user), pk=pk)
        raw_uid = (
            (request.data.get("user_id") if request.data.get("user_id") is not None else request.data.get("accounts_user_id"))
            if isinstance(request.data, dict)
            else None
        )
        if isinstance(raw_uid, bool) or not isinstance(raw_uid, int) or raw_uid < 1:
            raise ValidationError({"user_id": "user_id must be a positive integer."})
        if Farmer.objects.exclude(pk=farmer.pk).filter(accounts_user_id=raw_uid).exists():
            raise ValidationError({"user_id": "Another farmer is already linked to this Accounts user_id."})

        farmer.accounts_user_id = raw_uid
        local_user = User.objects.filter(pk=raw_uid).first()
        if local_user and not Farmer.objects.exclude(pk=farmer.pk).filter(user=local_user).exists():
            farmer.user = local_user
        farmer.save()
        return Response(FarmerSerializer(farmer).data)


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


class CensusViewSet(_Base):
    serializer_class = CensusSerializer

    def get_queryset(self):
        qs = censuses_for(self.request.user).prefetch_related("lines")
        p = self.request.query_params
        if p.get("farmer"):
            qs = qs.filter(farmer_id=p["farmer"])
        if p.get("campaign"):
            qs = qs.filter(campaign_id=p["campaign"])
        if p.get("q"):
            qs = qs.filter(farmer__full_name__icontains=p["q"]) | qs.filter(notes__icontains=p["q"])
        return qs


class CensusLineViewSet(_Base):
    serializer_class = CensusLineSerializer

    def get_queryset(self):
        qs = census_lines_for(self.request.user)
        p = self.request.query_params
        if p.get("census"):
            qs = qs.filter(census_id=p["census"])
        if p.get("farmer"):
            qs = qs.filter(census__farmer_id=p["farmer"])
        if p.get("campaign"):
            qs = qs.filter(census__campaign_id=p["campaign"])
        if p.get("species"):
            qs = qs.filter(species__iexact=p["species"])
        return qs

    def perform_create(self, serializer):
        census = serializer.validated_data.get("census")
        if not census:
            raise ValidationError({"census": "Ce champ est obligatoire."})
        serializer.save()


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
        self._admin_only()
        serializer.save()

    def perform_update(self, serializer):
        self._admin_only()
        serializer.save()


class FarmerBookletApiView(APIView):
    """GET /api/registry/booklet/<farmer_id>/"""
    permission_classes = [IsAuthenticated]

    def get(self, request, farmer_id):
        farmer = get_object_or_404(Farmer, pk=farmer_id)
        user = request.user
        if is_admin(user):
            pass
        elif is_vet_or_admin(user):
            if farmer.clinic_id != vet_clinic(user).id:
                raise PermissionDenied("Cannot read a farmer from another clinic.")
        elif is_farmer(user):
            own_farmer = getattr(user, "farmer_profile", None)
            if not own_farmer or own_farmer.id != farmer.id:
                raise PermissionDenied("A farmer cannot read another farmer's records.")
        else:
            raise PermissionDenied("Forbidden.")

        animals = list(farmer.animals.values("id", "tag_number", "species", "breed", "birth_date"))
        censuses = CensusSerializer(farmer.censuses.prefetch_related("lines").all(), many=True).data
        vaccinations = list(
            Vaccination.objects.filter(farmer_id=farmer.id)
            .select_related("batch", "campaign")
            .values("id", "animal_id", "batch__batch_number", "campaign__campaign_id", "vaccinated_at")
        )
        return Response({
            "farmer": FarmerSerializer(farmer).data,
            "animals": animals,
            "censuses": censuses,
            "vaccinations": vaccinations,
        })


# ---- minimal lookups for the Vet API & Report Service (service token) -------------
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
        return {
            "id": f.id,
            "full_name": f.full_name,
            "wilaya": f.wilaya,
            "clinic_id": f.clinic_id,
            "accounts_user_id": f.accounts_user_id,
            "is_active": f.is_active,
        }


class AnimalLookup(_Lookup):
    model = Animal

    def payload(self, a):
        return {"id": a.id, "farmer_id": a.farmer_id, "tag_number": a.tag_number, "species": a.species}


class CampaignLookup(_Lookup):
    model = Campaign

    def payload(self, c):
        return {
            "id": c.id,
            "name": c.name,
            "status": c.status,
            "target_species": c.target_species,
            "start_date": c.start_date.isoformat(),
            "end_date": c.end_date.isoformat(),
        }


class CampaignReportDataView(APIView):
    """GET /api/registry/campaign-report-data/<pk>/

    Called by the standalone Report microservice (`services/reports`) discovered via Consul
    to fetch campaign totals (Census + Vaccinations), batch stock & vial returns, and the
    Annex 1 holder list.
    """
    authentication_classes = []
    permission_classes = [HasServiceToken]

    SPECIES_NAMES = ["Cattle", "Sheep", "Goats", "Camels", "Poultry / other"]
    SPECIES_MAP = {
        "bovin": "Cattle",
        "cattle": "Cattle",
        "ovin": "Sheep",
        "sheep": "Sheep",
        "caprin": "Goats",
        "goats": "Goats",
        "goat": "Goats",
        "camelin": "Camels",
        "camels": "Camels",
        "camel": "Camels",
    }

    def _map_species(self, raw):
        if not raw:
            return "Poultry / other"
        return self.SPECIES_MAP.get(str(raw).strip().lower(), "Poultry / other")

    def get(self, request, pk):
        campaign = get_object_or_404(Campaign.objects.select_related("clinic"), pk=pk)

        counts = {s: {"target": 0, "presented": 0, "vaccinated": 0} for s in self.SPECIES_NAMES}

        # 1. Aggregate target & presented from CensusLine if recorded for this campaign (or clinic farmers)
        census_qs = CensusLine.objects.filter(census__campaign_id=campaign.pk)
        if not census_qs.exists():
            farmers_scope = Farmer.objects.filter(clinic=campaign.clinic) if campaign.clinic_id else Farmer.objects.all()
            census_qs = CensusLine.objects.filter(census__farmer__in=farmers_scope)

        for cl in census_qs:
            mapped = self._map_species(cl.species)
            counts[mapped]["target"] += cl.target_count
            counts[mapped]["presented"] += cl.presented_count

        # 2. Map animals & fallback target/presented if no CensusLines yet
        farmers_scope = Farmer.objects.filter(clinic=campaign.clinic) if campaign.clinic_id else Farmer.objects.all()
        animals = list(Animal.objects.filter(farmer__in=farmers_scope).select_related("farmer"))
        animal_by_id = {}
        animal_by_tag = {}
        for a in animals:
            mapped = self._map_species(a.species)
            animal_by_id[a.id] = (a, mapped)
            animal_by_tag[str(a.tag_number)] = (a, mapped)
            if not census_qs.exists():
                counts[mapped]["target"] += 1
                counts[mapped]["presented"] += 1

        # 3. Aggregate vaccinations from both MockVaccination and Salim's Vaccination ledger
        mock_vaccs = list(MockVaccination.objects.filter(campaign_id=campaign.pk).select_related("batch"))
        ledger_vaccs = list(
            Vaccination.objects.filter(campaign__campaign_id=campaign.pk).select_related("batch", "campaign")
        )

        holders_by_farmer = {}
        vaccinated_keys = set()

        for mv in mock_vaccs:
            if mv.status != "completed":
                continue
            key = f"id:{mv.animal_id}"
            animal_obj, mapped = animal_by_id.get(mv.animal_id, (None, "Cattle"))
            if key not in vaccinated_keys:
                vaccinated_keys.add(key)
                counts[mapped]["vaccinated"] += 1
            farmer_obj = animal_obj.farmer if animal_obj else Farmer.objects.filter(pk=mv.farmer_id).first()
            if farmer_obj:
                h = holders_by_farmer.setdefault(
                    farmer_obj.id,
                    {
                        "farmer_id": farmer_obj.id,
                        "farmer_name": farmer_obj.full_name,
                        "wilaya": farmer_obj.wilaya,
                        "phone": farmer_obj.phone,
                        "presented_count": farmer_obj.animals.count() or 1,
                        "vaccinated_count": 0,
                        "doses_administered": 0,
                        "batches": set(),
                        "tags": set(),
                    },
                )
                h["vaccinated_count"] += 1
                h["doses_administered"] += mv.doses_administered
                h["batches"].add(mv.batch.lot_number)
                if animal_obj:
                    h["tags"].add(animal_obj.tag_number)

        for lv in ledger_vaccs:
            eff_doses = 1 + sum(c.dose_delta for c in lv.corrections.all())
            if eff_doses <= 0:
                continue
            key = f"tag:{lv.animal_id}"
            animal_obj, mapped = animal_by_tag.get(str(lv.animal_id), (None, "Cattle"))
            if not animal_obj and str(lv.animal_id).isdigit():
                animal_obj, mapped = animal_by_id.get(int(lv.animal_id), (None, "Cattle"))
                key = f"id:{lv.animal_id}"
            if key in vaccinated_keys:
                continue
            vaccinated_keys.add(key)
            counts[mapped]["vaccinated"] += 1
            farmer_obj = (
                animal_obj.farmer
                if animal_obj
                else (Farmer.objects.filter(pk=lv.farmer_id).first() if lv.farmer_id else None)
            )
            if farmer_obj:
                h = holders_by_farmer.setdefault(
                    farmer_obj.id,
                    {
                        "farmer_id": farmer_obj.id,
                        "farmer_name": farmer_obj.full_name,
                        "wilaya": farmer_obj.wilaya,
                        "phone": farmer_obj.phone,
                        "presented_count": farmer_obj.animals.count() or 1,
                        "vaccinated_count": 0,
                        "doses_administered": 0,
                        "batches": set(),
                        "tags": set(),
                    },
                )
                h["vaccinated_count"] += 1
                h["doses_administered"] += eff_doses
                h["batches"].add(lv.batch.batch_number)
                h["tags"].add(animal_obj.tag_number if animal_obj else str(lv.animal_id))

        for s in self.SPECIES_NAMES:
            if counts[s]["vaccinated"] > counts[s]["presented"]:
                counts[s]["presented"] = counts[s]["vaccinated"]
            if counts[s]["presented"] > counts[s]["target"]:
                counts[s]["target"] = counts[s]["presented"]

        species_rows = [{"species": name, **counts[name]} for name in self.SPECIES_NAMES]

        # 4. Aggregate batch balances & vial returns
        batch_inputs = []
        seen_lots = set()
        mock_by_lot = {mb.lot_number: mb for mb in MockBatch.objects.filter(campaign_id=campaign.pk)}

        for vb in VaccineBatch.objects.filter(campaign__campaign_id=campaign.pk).select_related("campaign"):
            seen_lots.add(vb.batch_number)
            mb_match = mock_by_lot.get(vb.batch_number) or MockBatch.objects.filter(lot_number=vb.batch_number).first()
            vr = VialReturn.objects.filter(batch=vb).first()
            broken_lost = (vr.broken_vials + vr.lost_vials) if vr else 0
            sealed_ret = vr.unused_vials if vr else 0
            empty_ret = vr.empty_vials if vr else 0
            batch_inputs.append({
                "vaccine": mb_match.vaccine_name if mb_match else (campaign.target_species or "Vaccine"),
                "batch_no": vb.batch_number,
                "expiry": mb_match.expiration_date.strftime("%d/%m/%Y") if mb_match else "—",
                "vials_received": vb.vial_count,
                "doses_per_vial": vb.doses_per_vial,
                "doses_used": vb.doses_administered,
                "sealed_returned": sealed_ret,
                "empty_returned": empty_ret,
                "broken_lost": broken_lost,
                "counted_remaining": vb.doses_remaining - (broken_lost * vb.doses_per_vial),
            })

        for mb in MockBatch.objects.filter(campaign_id=campaign.pk):
            if mb.lot_number in seen_lots:
                continue
            used = sum(v.doses_administered for v in mock_vaccs if v.batch_id == mb.id and v.status == "completed")
            total_doses = mb.balance_doses + used
            vials_rec = max(1, (total_doses + mb.doses_per_vial - 1) // mb.doses_per_vial)
            batch_inputs.append({
                "vaccine": mb.vaccine_name,
                "batch_no": mb.lot_number,
                "expiry": mb.expiration_date.strftime("%d/%m/%Y"),
                "vials_received": vials_rec,
                "doses_per_vial": mb.doses_per_vial,
                "doses_used": used,
                "sealed_returned": 0,
                "empty_returned": 0,
                "broken_lost": 0,
                "counted_remaining": mb.balance_doses,
            })

        holders_list = []
        for h in holders_by_farmer.values():
            pres = max(h["presented_count"], h["vaccinated_count"])
            holders_list.append({
                "farmer_id": h["farmer_id"],
                "farmer_name": h["farmer_name"],
                "wilaya": h["wilaya"],
                "phone": h["phone"],
                "presented_count": pres,
                "vaccinated_count": h["vaccinated_count"],
                "doses_administered": h["doses_administered"],
                "batch_numbers": ", ".join(sorted(h["batches"])),
                "animal_tags": ", ".join(sorted(h["tags"])),
            })

        wilaya = campaign.clinic.wilaya if campaign.clinic else (campaign.location or "—")
        totals = {
            "target": sum(r["target"] for r in species_rows),
            "presented": sum(r["presented"] for r in species_rows),
            "vaccinated": sum(r["vaccinated"] for r in species_rows),
        }
        return Response({
            "campaign": {
                "id": campaign.pk,
                "name": campaign.name,
                "wilaya": wilaya,
                "location": campaign.location or "—",
                "start_date": campaign.start_date.strftime("%d/%m/%Y"),
                "end_date": campaign.end_date.strftime("%d/%m/%Y"),
                "status": campaign.status,
                "status_display": campaign.get_status_display(),
                "clinic_name": campaign.clinic.name if campaign.clinic else "—",
                "responsible": f"Veterinary Service ({campaign.clinic.name})" if campaign.clinic else "Veterinary Service",
            },
            "species_rows": species_rows,
            "totals": totals,
            "batches": batch_inputs,
            "holders": holders_list,
            "annex1_holders": holders_list,
        })
