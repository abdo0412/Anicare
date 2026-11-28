"""Development data: python manage.py seed_demo   (safe to run twice). DO NOT use in production."""
from datetime import date, timedelta
import base64

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand

from mock_vet_api.models import MockBatch, MockVaccination
from registry.models import (
    Animal,
    Campaign,
    Census,
    CensusLine,
    Clinic,
    Farmer,
    RegistrationRequest,
    VetAppointment,
    VetProfile,
)
from vaccination.models import CampaignStock, Vaccination, VaccineBatch


class Command(BaseCommand):
    help = "Create a demo clinic, veterinarian, farmers, animals, censuses, campaigns, batches, and pending registrations."

    def handle(self, *args, **opts):
        User, today = get_user_model(), date.today()

        # Migrate any legacy French-named demo rows in-place so re-running seed_demo cleans existing DBs too
        Clinic.objects.filter(name="Clinique Boumerdès").update(
            name="Boumerdes Veterinary Clinic",
            wilaya="Boumerdes",
            address="Independence Avenue, Boumerdes",
        )
        Clinic.objects.filter(name="Clinique Blida Centre").update(
            name="Blida Central Veterinary Clinic",
            wilaya="Blida",
            address="Larbi Tebessi Blvd, Blida",
        )
        Farmer.objects.filter(wilaya="Boumerdès").update(wilaya="Boumerdes")
        Animal.objects.filter(species="Bovin").update(species="Cattle")
        Animal.objects.filter(species="Ovin").update(species="Sheep")
        Animal.objects.filter(species="Caprin").update(species="Goat")
        Animal.objects.filter(species="Camelin").update(species="Camel")
        CensusLine.objects.filter(species="Bovin").update(species="Cattle")
        CensusLine.objects.filter(species="Ovin").update(species="Sheep")
        CensusLine.objects.filter(species="Caprin").update(species="Goat")
        Census.objects.filter(notes="Recensement initial campagne FMD automne").update(
            notes="Initial autumn FMD campaign census"
        )
        Census.objects.filter(notes="Recensement agriculteur invité").update(
            notes="Invited farmer herd census"
        )
        Campaign.objects.filter(name="Campagne FMD automne").update(
            name="Autumn FMD Campaign",
            target_species="Cattle",
            location="Boumerdes",
        )
        Campaign.objects.filter(name="Campagne ovins printemps").update(
            name="Spring Sheep Pox Campaign",
            target_species="Sheep",
        )
        MockBatch.objects.filter(vaccine_name="Brucellose").update(vaccine_name="Brucellosis")
        MockBatch.objects.filter(vaccine_name="Clavelée ovine").update(vaccine_name="Sheep Pox")

        clinic, _ = Clinic.objects.get_or_create(
            name="Boumerdes Veterinary Clinic",
            defaults={"wilaya": "Boumerdes", "phone": "024812345", "address": "Independence Avenue, Boumerdes"},
        )
        clinic2, _ = Clinic.objects.get_or_create(
            name="Blida Central Veterinary Clinic",
            defaults={"wilaya": "Blida", "phone": "025412233", "address": "Larbi Tebessi Blvd, Blida"},
        )

        vet, made = User.objects.get_or_create(
            username="vet1",
            defaults={"first_name": "Amine", "last_name": "Benali", "email": "amine.benali@anicar.dz"},
        )
        if made:
            vet.set_password("vet12345")
            vet.save()
        VetProfile.objects.get_or_create(user=vet, defaults={"clinic": clinic, "license_number": "DZ-VET-2024-089"})

        admin, made = User.objects.get_or_create(
            username="admin",
            defaults={"first_name": "Abdellah", "last_name": "Bengriche", "is_staff": True, "is_superuser": True, "email": "admin@anicar.dz"},
        )
        if made:
            admin.set_password("admin12345")
            admin.save()

        farmer_user, made = User.objects.get_or_create(
            username="farmer1",
            defaults={"first_name": "Karim", "last_name": "Haddad", "email": "karim.haddad@mail.dz"},
        )
        if made:
            farmer_user.set_password("farmer12345")
            farmer_user.save()

        karim_farmer = None
        samir_farmer = None
        for name, phone, wilaya, animals in [
            ("Karim Haddad", "0555123456", "Boumerdes", [("0142", "Cattle"), ("0143", "Sheep")]),
            ("Samir Amrani", "0661234567", "Tizi Ouzou", [("0310", "Sheep"), ("0311", "Goat")]),
        ]:
            farmer, _ = Farmer.objects.get_or_create(
                full_name=name,
                defaults={"phone": phone, "wilaya": wilaya, "clinic": clinic},
            )
            if name == "Karim Haddad":
                karim_farmer = farmer
                if farmer.user_id != farmer_user.pk or farmer.accounts_user_id != farmer_user.pk:
                    farmer.user = farmer_user
                    farmer.accounts_user_id = farmer_user.pk
                    farmer.save(update_fields=["user", "accounts_user_id"])
            elif name == "Samir Amrani":
                samir_farmer = farmer
            for tag, species in animals:
                Animal.objects.get_or_create(farmer=farmer, tag_number=tag, defaults={"species": species})

        active, _ = Campaign.objects.get_or_create(
            name="Autumn FMD Campaign",
            defaults={
                "target_species": "Cattle",
                "start_date": today - timedelta(days=10),
                "end_date": today + timedelta(days=30),
                "location": "Boumerdes",
                "status": "active",
                "clinic": clinic,
            },
        )
        Campaign.objects.get_or_create(
            name="Spring Sheep Pox Campaign",
            defaults={
                "target_species": "Sheep",
                "start_date": today + timedelta(days=60),
                "end_date": today + timedelta(days=90),
                "status": "planned",
                "clinic": clinic,
            },
        )

        # Seed Census and CensusLine for Karim and Samir (deduplicate any multi-day seed runs)
        if karim_farmer:
            existing_k = list(Census.objects.filter(farmer=karim_farmer, campaign=active).order_by("id"))
            if len(existing_k) > 1:
                Census.objects.filter(pk__in=[c.pk for c in existing_k[1:]]).delete()
            karim_census = existing_k[0] if existing_k else Census.objects.create(
                farmer=karim_farmer,
                campaign=active,
                census_date=today - timedelta(days=5),
                notes="Initial autumn FMD campaign census",
            )
            CensusLine.objects.get_or_create(
                census=karim_census,
                species="Cattle",
                defaults={"target_count": 10, "presented_count": 8},
            )
            CensusLine.objects.get_or_create(
                census=karim_census,
                species="Sheep",
                defaults={"target_count": 15, "presented_count": 12},
            )
        if samir_farmer:
            existing_s = list(Census.objects.filter(farmer=samir_farmer, campaign=active).order_by("id"))
            if len(existing_s) > 1:
                Census.objects.filter(pk__in=[c.pk for c in existing_s[1:]]).delete()
            samir_census = existing_s[0] if existing_s else Census.objects.create(
                farmer=samir_farmer,
                campaign=active,
                census_date=today - timedelta(days=3),
                notes="Invited farmer herd census",
            )
            CensusLine.objects.get_or_create(
                census=samir_census,
                species="Sheep",
                defaults={"target_count": 20, "presented_count": 18},
            )

        for lot, vaccine, days, balance, camp in [
            ("LOT-A1", "FMD", 200, 400, active.pk),
            ("LOT-B2", "Brucellosis", 90, 30, None),
            ("LOT-C3", "PPR", -5, 100, None),
            ("LOT-D4", "Sheep Pox", 18, 120, active.pk),
        ]:
            MockBatch.objects.get_or_create(
                lot_number=lot,
                defaults={
                    "vaccine_name": vaccine,
                    "expiration_date": today + timedelta(days=days),
                    "balance_doses": balance,
                    "campaign_id": camp,
                },
            )
        camp_stock, _ = CampaignStock.objects.get_or_create(campaign_id=active.pk)
        vb_a1, _ = VaccineBatch.objects.get_or_create(
            batch_number="LOT-A1",
            defaults={"campaign": camp_stock, "vial_count": 40, "doses_per_vial": 10},
        )
        mock_a1 = MockBatch.objects.filter(lot_number="LOT-A1").first()
        if karim_farmer and mock_a1:
            for idx, animal in enumerate(karim_farmer.animals.all(), start=1):
                MockVaccination.objects.get_or_create(
                    idempotency_key=f"seed-vacc-{karim_farmer.pk}-{animal.pk}",
                    defaults={
                        "farmer_id": karim_farmer.pk,
                        "animal_id": animal.pk,
                        "campaign_id": active.pk,
                        "batch": mock_a1,
                        "vaccination_date": today - timedelta(days=idx),
                        "doses_administered": 1,
                        "next_due_date": today + timedelta(days=180),
                        "veterinarian_id": vet.pk,
                        "notes": "Routine campaign vaccination",
                    },
                )
                Vaccination.objects.get_or_create(
                    campaign=camp_stock,
                    batch=vb_a1,
                    farmer_id=karim_farmer.pk,
                    animal_id=str(animal.pk),
                )

        # Bilingual EN/AR Official Veterinary Certificate SVG (zero French)
        sample_vet_svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="680" height="420" viewBox="0 0 680 420">'
            '<rect width="680" height="420" fill="#F5F7F2" stroke="#15803D" stroke-width="6" rx="12"/>'
            '<rect x="18" y="18" width="644" height="384" fill="none" stroke="#B7D3C4" stroke-width="2" rx="8"/>'
            '<text x="340" y="58" text-anchor="middle" font-family="Georgia,serif" font-size="16" font-weight="bold" fill="#143325">'
            'PEOPLE\'S DEMOCRATIC REPUBLIC OF ALGERIA · الجمهورية الجزائرية الديمقراطية الشعبية</text>'
            '<text x="340" y="86" text-anchor="middle" font-family="Arial,sans-serif" font-size="13" fill="#15803D">'
            'MINISTRY OF AGRICULTURE — NATIONAL VETERINARY AUTHORITY · المصالح البيطرية الوطنية</text>'
            '<line x1="80" y1="104" x2="600" y2="104" stroke="#15803D" stroke-width="1.5"/>'
            '<text x="340" y="144" text-anchor="middle" font-family="Georgia,serif" font-size="20" font-weight="bold" fill="#143325">'
            'VETERINARY PRACTICE LICENSE · شهادة الاعتماد البيطري</text>'
            '<text x="70" y="192" font-family="Arial,sans-serif" font-size="14" fill="#143325">'
            'Holder / الحامل : Dr. Meriem Khelifi</text>'
            '<text x="70" y="222" font-family="Arial,sans-serif" font-size="14" fill="#143325">'
            'National License No. / رقم الاعتماد : DZ-VET-2025-142</text>'
            '<text x="70" y="252" font-family="Arial,sans-serif" font-size="14" fill="#143325">'
            'Wilaya &amp; Clinic / الولاية والعيادة : Blida — Blida Central Veterinary Clinic</text>'
            '<text x="70" y="282" font-family="Arial,sans-serif" font-size="14" fill="#143325">'
            'Specialty / التخصص : Ruminant Pathology &amp; Sanitary Prophylaxis</text>'
            '<circle cx="535" cy="315" r="46" fill="none" stroke="#15803D" stroke-width="3" stroke-dasharray="6,3"/>'
            '<text x="535" y="312" text-anchor="middle" font-family="Arial,sans-serif" font-size="10" font-weight="bold" fill="#15803D">OFFICIAL SEAL</text>'
            '<text x="535" y="328" text-anchor="middle" font-family="Arial,sans-serif" font-size="10" fill="#15803D">D.S.V. ALGERIA</text>'
            '<text x="70" y="355" font-family="Georgia,serif" font-size="13" font-style="italic" fill="#4A6356">'
            'Verified digital credential for AniCare registration · وثيقة ممسوحة ومعتمدة</text>'
            '</svg>'
        )
        sample_cert_b64 = base64.b64encode(sample_vet_svg.encode("utf-8")).decode("ascii")

        demo_registrations = [
            {
                "username": "dr_meriem",
                "full_name": "Dr. Meriem Khelifi",
                "role": RegistrationRequest.Role.VETERINARIAN,
                "phone": "0550987654",
                "email": "m.khelifi@vet-blida.dz",
                "wilaya": "Blida",
                "clinic_name": "Blida Central Veterinary Clinic",
                "license_number": "DZ-VET-2025-142",
                "specialty": "Ruminant Pathology & Sanitary Prophylaxis",
                "certificate_filename": "veterinary_license_dr_meriem.svg",
                "certificate_mime": "image/svg+xml",
                "certificate_data": sample_cert_b64,
                "status": RegistrationRequest.Status.PENDING,
            },
            {
                "username": "farmer_youssef",
                "full_name": "Youssef Mansouri",
                "role": RegistrationRequest.Role.FARMER,
                "phone": "0662334455",
                "email": "youssef.mansouri@mail.dz",
                "wilaya": "Boumerdes",
                "clinic_name": "Boumerdes Veterinary Clinic",
                "license_number": "",
                "farm_address": "Mansouri Holding, Zemouri Road, Boumerdes",
                "livestock_species": "Cattle, Sheep",
                "herd_size": 45,
                "status": RegistrationRequest.Status.PENDING,
            },
            {
                "username": "clinic_setif",
                "full_name": "El Hidhab Veterinary Clinic",
                "role": RegistrationRequest.Role.CLINIC,
                "phone": "036512233",
                "email": "contact@elhidhab-vet.dz",
                "wilaya": "Setif",
                "clinic_name": "El Hidhab Veterinary Clinic",
                "license_number": "DZ-CAB-19-044",
                "farm_address": "El Hidhab District, Setif",
                "certificate_filename": "clinic_authorization_setif.svg",
                "certificate_mime": "image/svg+xml",
                "certificate_data": sample_cert_b64,
                "status": RegistrationRequest.Status.PENDING,
            },
        ]
        for item in demo_registrations:
            obj, created = RegistrationRequest.objects.get_or_create(
                username=item["username"],
                defaults={**item, "password_hash": make_password("demo12345")},
            )
            if not created:
                for k, v in item.items():
                    if k != "status":
                        setattr(obj, k, v)
                obj.save()

        if karim_farmer:
            first_animal = karim_farmer.animals.filter(tag_number="0143").first() or karim_farmer.animals.first()
            VetAppointment.objects.get_or_create(
                farmer=karim_farmer,
                clinic=clinic,
                request_type=VetAppointment.RequestType.VACCINATION,
                reason="Requesting FMD booster vaccination for sheep #0143",
                defaults={
                    "animal": first_animal,
                    "campaign": active,
                    "preferred_date": today + timedelta(days=2),
                    "status": VetAppointment.Status.SCHEDULED,
                    "scheduled_date": today + timedelta(days=2),
                    "vet_notes": "Confirmed by Dr. Amine Benali — Morning farm visit at 09:30.",
                    "farmer_notified": True,
                },
            )
            VetAppointment.objects.get_or_create(
                farmer=karim_farmer,
                clinic=clinic,
                request_type=VetAppointment.RequestType.CHECKUP,
                reason="Pre-season herd health checkup before grazing movement",
                defaults={
                    "preferred_date": today + timedelta(days=5),
                    "status": VetAppointment.Status.PENDING,
                },
            )

        self.stdout.write(self.style.SUCCESS("Demo data ready. Admin: admin / admin12345  |  Vet: vet1 / vet12345  |  Farmer: farmer1 / farmer12345"))
