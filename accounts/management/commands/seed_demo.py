from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User


class Command(BaseCommand):
    help = "Create demo users (development only): one vet, one farmer."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo only runs with DEBUG=1 (development).")
        for username, role in [("vet_demo", User.Role.VET), ("farmer_demo", User.Role.FARMER)]:
            user, created = User.objects.get_or_create(username=username, defaults={"role": role})
            if created:
                user.set_password("demo12345")
                user.save()
            self.stdout.write(f"{'created' if created else 'exists '} {username} ({role}) password: demo12345")
