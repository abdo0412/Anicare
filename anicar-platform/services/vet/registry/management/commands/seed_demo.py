"""Development data: python manage.py seed_demo   (safe to run twice). DO NOT use in production."""
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from mock_vet_api.models import MockBatch
from registry.models import Animal, Campaign, Clinic, Farmer, VetProfile
from vaccination.models import CampaignStock, VaccineBatch


class Command(BaseCommand):
    help = "Create a demo clinic, veterinarian, farmers, animals, campaigns and ledger batches."

    def handle(self, *args, **opts):
        User, today = get_user_model(), date.today()
        clinic, _ = Clinic.objects.get_or_create(name="Clinique Boumerdès", defaults={"wilaya": "Boumerdès"})
        vet, made = User.objects.get_or_create(username="vet1", defaults={"first_name": "Amine", "last_name": "Benali"})
        if made:
            vet.set_password("vet12345")
            vet.save()
        VetProfile.objects.get_or_create(user=vet, defaults={"clinic": clinic})
        admin, made = User.objects.get_or_create(username="admin", defaults={"is_staff": True, "is_superuser": True})
        if made:
            admin.set_password("admin12345")
            admin.save()
        for name, phone, wilaya, animals in [
            ("Karim Haddad", "0555123456", "Boumerdès", [("0142", "Bovin"), ("0143", "Ovin")]),
            ("Samir Amrani", "0661234567", "Tizi Ouzou", [("0310", "Ovin"), ("0311", "Caprin")]),
        ]:
            farmer, _ = Farmer.objects.get_or_create(full_name=name, defaults={"phone": phone, "wilaya": wilaya, "clinic": clinic})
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
        for lot, vaccine, days, balance, camp in [
            ("LOT-A1", "FMD", 200, 400, active.pk),
            ("LOT-B2", "Brucellose", 90, 30, None),
            ("LOT-C3", "PPR", -5, 100, None),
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
        # Also seed CampaignStock and VaccineBatch in the vaccination app
        camp_stock, _ = CampaignStock.objects.get_or_create(campaign_id=active.pk)
        VaccineBatch.objects.get_or_create(
            batch_number="LOT-A1",
            defaults={"campaign": camp_stock, "vial_count": 40, "doses_per_vial": 10},
        )
        self.stdout.write(self.style.SUCCESS("Demo data ready. Vet login: vet1 / vet12345  |  Admin: admin / admin12345"))
