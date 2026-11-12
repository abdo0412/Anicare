from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from identity.models import AccountProfile

User = get_user_model()


class Command(BaseCommand):
    help = "Seed demo accounts across roles (administrator, veterinarian, farmer) and statuses (active, pending, invited, suspended)."

    def handle(self, *args, **options):
        accounts_spec = [
            {
                "username": "admin",
                "password": "password123",
                "email": "admin@anicar.dz",
                "full_name": "National Administrator",
                "role": AccountProfile.Role.ADMINISTRATOR,
                "status": AccountProfile.Status.ACTIVE,
                "clinic_id": None,
                "wilaya": "Alger",
                "phone": "+213550000000",
                "is_staff": True,
                "is_superuser": True,
            },
            {
                "username": "vet_alger",
                "password": "password123",
                "email": "amina.benali@anicar.dz",
                "full_name": "Dr. Amina Benali",
                "role": AccountProfile.Role.VETERINARIAN,
                "status": AccountProfile.Status.ACTIVE,
                "clinic_id": 1,
                "wilaya": "Alger",
                "phone": "+213550112233",
                "license_number": "VET-16-001",
            },
            {
                "username": "vet_blida",
                "password": "password123",
                "email": "karim.hadj@anicar.dz",
                "full_name": "Dr. Karim Hadj",
                "role": AccountProfile.Role.VETERINARIAN,
                "status": AccountProfile.Status.ACTIVE,
                "clinic_id": 2,
                "wilaya": "Blida",
                "phone": "+213550445566",
                "license_number": "VET-09-042",
            },
            {
                "username": "farmer_kamel",
                "password": "password123",
                "email": "kamel@ferme.dz",
                "full_name": "Kamel Boudiaf",
                "role": AccountProfile.Role.FARMER,
                "status": AccountProfile.Status.ACTIVE,
                "clinic_id": 1,
                "wilaya": "Alger",
                "phone": "+213661102030",
            },
            {
                "username": "farmer_rachid",
                "password": "password123",
                "email": "rachid@ferme.dz",
                "full_name": "Rachid Mansouri",
                "role": AccountProfile.Role.FARMER,
                "status": AccountProfile.Status.ACTIVE,
                "clinic_id": 1,
                "wilaya": "Alger",
                "phone": "+213661405060",
            },
            {
                "username": "invited_farmer_ali",
                "password": None,
                "email": "",
                "full_name": "Ali Zerrouki",
                "role": AccountProfile.Role.FARMER,
                "status": AccountProfile.Status.INVITED,
                "clinic_id": 1,
                "wilaya": "Alger",
                "phone": "+213661998877",
            },
            {
                "username": "pending_vet_yassine",
                "password": "password123",
                "email": "yassine@anicar.dz",
                "full_name": "Dr. Yassine Merabet",
                "role": AccountProfile.Role.VETERINARIAN,
                "status": AccountProfile.Status.PENDING,
                "clinic_id": 1,
                "wilaya": "Alger",
                "phone": "+213552112233",
                "license_number": "ONV-2026-884",
            },
        ]

        for spec in accounts_spec:
            user, _ = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "is_staff": spec.get("is_staff", False),
                    "is_superuser": spec.get("is_superuser", False),
                    "is_active": spec["status"] == AccountProfile.Status.ACTIVE,
                },
            )
            user.email = spec["email"]
            user.is_staff = spec.get("is_staff", False)
            user.is_superuser = spec.get("is_superuser", False)
            if spec["password"]:
                user.set_password(spec["password"])
            else:
                user.set_unusable_password()
            user.save()

            profile, _ = AccountProfile.objects.get_or_create(user=user)
            profile.role = spec["role"]
            profile.status = spec["status"]
            profile.full_name = spec["full_name"]
            profile.clinic_id = spec["clinic_id"]
            profile.wilaya = spec["wilaya"]
            profile.phone = spec["phone"]
            profile.license_number = spec.get("license_number", "")
            profile.save()

        self.stdout.write(self.style.SUCCESS("Accounts service demo users seeded."))
