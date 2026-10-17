from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase

from .models import VaccineBatch, VialReturn

User = get_user_model()


class BalanceTests(TestCase):
    def setUp(self):
        self.vet = User.objects.create_user(
            username="vet1", password="pass12345", role=User.Role.VET
        )
        self.batch = VaccineBatch.objects.create(
            veterinarian=self.vet,
            vaccine="PPR",
            batch_number="L1",
            vials_received=10,
            doses_per_vial=50,
            received_date=date.today(),
        )

    def test_doses_received(self):
        self.assertEqual(self.batch.doses_received, 500)

    def test_remaining_equals_received_without_usage(self):
        self.assertEqual(self.batch.remaining_doses, 500)

    def test_unused_return_reduces_available_doses(self):
        VialReturn.objects.create(
            batch=self.batch, unused_vials=2, return_date=date.today()
        )
        self.assertEqual(self.batch.remaining_doses, 400)

    def test_broken_vials_are_counted(self):
        VialReturn.objects.create(
            batch=self.batch, broken_or_lost_vials=1, return_date=date.today()
        )
        self.assertEqual(self.batch.vials_broken_lost, 1)
        self.assertEqual(self.batch.remaining_doses, 450)

    def test_several_returns_add_up(self):
        VialReturn.objects.create(
            batch=self.batch, empty_vials=3, return_date=date.today()
        )
        VialReturn.objects.create(
            batch=self.batch, empty_vials=2, return_date=date.today()
        )
        self.assertEqual(self.batch.vials_empty_returned, 5)

    def test_cannot_vaccinate_more_than_remaining(self):
        self.assertTrue(self.batch.can_vaccinate(500))
        self.assertFalse(self.batch.can_vaccinate(501))
        self.assertFalse(self.batch.can_vaccinate(0))