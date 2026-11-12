from datetime import date, timedelta

from django.core.management.base import BaseCommand

from cases.models import Case, CaseUpdate


class Command(BaseCommand):
    help = "Seed demo farmer requests (Case and CaseUpdate) in the Requests service."

    def handle(self, *args, **options):
        if Case.objects.exists():
            self.stdout.write("Requests service demo cases already exist.")
            return

        c1 = Case.objects.create(
            farmer_id=1,
            farmer_user_id=4,
            farmer_name="Kamel Boudiaf",
            clinic_id=1,
            animal_tag="DZ-16-001",
            species="Cattle",
            request_type=Case.RequestType.VACCINATION,
            subject="FMD booster vaccination request for 3 heifers",
            description="Three young cattle added to the herd need Foot-and-Mouth vaccination before the campaign closes.",
            preferred_date=date.today() + timedelta(days=3),
            status=Case.Status.SCHEDULED,
        )
        CaseUpdate.objects.create(
            case=c1,
            author_user_id=4,
            author_role="farmer",
            author_name="Kamel Boudiaf",
            message="Submitted request for FMD booster visit.",
            new_status=Case.Status.OPEN,
        )
        CaseUpdate.objects.create(
            case=c1,
            author_user_id=2,
            author_role="veterinarian",
            author_name="Dr. Amina Benali",
            message="Visit scheduled for Thursday morning with batch LOT-FMD-2026-A.",
            new_status=Case.Status.SCHEDULED,
        )

        c2 = Case.objects.create(
            farmer_id=2,
            farmer_user_id=5,
            farmer_name="Rachid Mansouri",
            clinic_id=1,
            animal_tag="DZ-16-011",
            species="Sheep",
            request_type=Case.RequestType.EMERGENCY,
            subject="Fever and lameness in two ewes",
            description="Two adult ewes showing high fever and reluctance to walk since yesterday.",
            preferred_date=date.today() + timedelta(days=1),
            status=Case.Status.OPEN,
        )
        CaseUpdate.objects.create(
            case=c2,
            author_user_id=5,
            author_role="farmer",
            author_name="Rachid Mansouri",
            message="Urgent inspection requested.",
            new_status=Case.Status.OPEN,
        )

        self.stdout.write(self.style.SUCCESS("Requests service demo cases seeded."))
