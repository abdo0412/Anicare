"""Development data: python manage.py seed_demo   (safe to run twice). DO NOT use in production."""
from datetime import date, timedelta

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
        clinic, _ = Clinic.objects.get_or_create(name="Clinique Boumerdès", defaults={"wilaya": "Boumerdès", "phone": "024812345", "address": "Rue de l'Indépendance, Boumerdès"})
        clinic2, _ = Clinic.objects.get_or_create(name="Clinique Blida Centre", defaults={"wilaya": "Blida", "phone": "025412233", "address": "Bd Larbi Tebessi, Blida"})

        vet, made = User.objects.get_or_create(username="vet1", defaults={"first_name": "Amine", "last_name": "Benali", "email": "amine.benali@anicar.dz"})
        if made:
            vet.set_password("vet12345")
            vet.save()
        VetProfile.objects.get_or_create(user=vet, defaults={"clinic": clinic, "license_number": "DZ-VET-2024-089"})

        admin, made = User.objects.get_or_create(username="admin", defaults={"first_name": "Abdellah", "last_name": "Bengriche", "is_staff": True, "is_superuser": True, "email": "admin@anicar.dz"})
        if made:
            admin.set_password("admin12345")
            admin.save()

        farmer_user, made = User.objects.get_or_create(username="farmer1", defaults={"first_name": "Karim", "last_name": "Haddad", "email": "karim.haddad@mail.dz"})
        if made:
            farmer_user.set_password("farmer12345")
            farmer_user.save()

        karim_farmer = None
        samir_farmer = None
        for name, phone, wilaya, animals in [
            ("Karim Haddad", "0555123456", "Boumerdès", [("0142", "Bovin"), ("0143", "Ovin")]),
            ("Samir Amrani", "0661234567", "Tizi Ouzou", [("0310", "Ovin"), ("0311", "Caprin")]),
        ]:
            farmer, _ = Farmer.objects.get_or_create(full_name=name, defaults={"phone": phone, "wilaya": wilaya, "clinic": clinic})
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
            name="Campagne FMD automne",
            defaults={
                "target_species": "Bovin",
                "start_date": today - timedelta(days=10),
                "end_date": today + timedelta(days=30),
                "location": "Boumerdès",
                "status": "active",
                "clinic": clinic,
            },
        )
        Campaign.objects.get_or_create(
            name="Campagne ovins printemps",
            defaults={
                "target_species": "Ovin",
                "start_date": today + timedelta(days=60),
                "end_date": today + timedelta(days=90),
                "status": "planned",
                "clinic": clinic,
            },
        )

        # Seed Census and CensusLine for Karim and Samir (invited farmer)
        if karim_farmer:
            karim_census, _ = Census.objects.get_or_create(
                farmer=karim_farmer,
                campaign=active,
                census_date=today - timedelta(days=5),
                defaults={"notes": "Recensement initial campagne FMD automne"},
            )
            CensusLine.objects.get_or_create(
                census=karim_census,
                species="Bovin",
                defaults={"target_count": 10, "presented_count": 8},
            )
            CensusLine.objects.get_or_create(
                census=karim_census,
                species="Ovin",
                defaults={"target_count": 15, "presented_count": 12},
            )
        if samir_farmer:
            samir_census, _ = Census.objects.get_or_create(
                farmer=samir_farmer,
                campaign=active,
                census_date=today - timedelta(days=3),
                defaults={"notes": "Recensement agriculteur invité"},
            )
            CensusLine.objects.get_or_create(
                census=samir_census,
                species="Ovin",
                defaults={"target_count": 20, "presented_count": 18},
            )

        for lot, vaccine, days, balance, camp in [
            ("LOT-A1", "FMD", 200, 400, active.pk),
            ("LOT-B2", "Brucellose", 90, 30, None),
            ("LOT-C3", "PPR", -5, 100, None),
            ("LOT-D4", "Clavelée ovine", 18, 120, active.pk),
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

        # Seed pending registration requests for UC-ADMIN-01 (Validate registrations)
        demo_registrations = [
            {
                "username": "dr_meriem",
                "full_name": "Dr. Meriem Khelifi",
                "role": RegistrationRequest.Role.VETERINARIAN,
                "phone": "0550987654",
                "email": "m.khelifi@vet-blida.dz",
                "wilaya": "Blida",
                "clinic_name": "Clinique Blida Centre",
                "license_number": "DZ-VET-2025-142",
                "status": RegistrationRequest.Status.PENDING,
            },
            {
                "username": "farmer_youssef",
                "full_name": "Youssef Mansouri",
                "role": RegistrationRequest.Role.FARMER,
                "phone": "0662334455",
                "email": "youssef.mansouri@mail.dz",
                "wilaya": "Boumerdès",
                "clinic_name": "Clinique Boumerdès",
                "license_number": "",
                "status": RegistrationRequest.Status.PENDING,
            },
            {
                "username": "clinic_setif",
                "full_name": "Cabinet Vétérinaire El Hidhab",
                "role": RegistrationRequest.Role.CLINIC,
                "phone": "036512233",
                "email": "contact@elhidhab-vet.dz",
                "wilaya": "Sétif",
                "clinic_name": "Cabinet Vétérinaire El Hidhab",
                "license_number": "DZ-CAB-19-044",
                "status": RegistrationRequest.Status.PENDING,
            },
        ]
        for item in demo_registrations:
            RegistrationRequest.objects.get_or_create(
                username=item["username"],
                defaults={**item, "password_hash": make_password("demo12345")},
            )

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
