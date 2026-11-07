import uuid
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from mock_vet_api.models import MockBatch, MockStockOp, MockVaccination
from registry.models import Animal, Campaign, Clinic, Farmer, VetProfile
from vetpages.models import OperationLog

User = get_user_model()


class VetpagesAndLedgerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.today = date.today()
        cls.clinic = Clinic.objects.create(name="Clinique Alger", wilaya="Alger")
        cls.other_clinic = Clinic.objects.create(name="Clinique Oran", wilaya="Oran")

        cls.vet = User.objects.create_user("vet1", password="x")
        VetProfile.objects.create(user=cls.vet, clinic=cls.clinic)

        cls.farmer = Farmer.objects.create(
            full_name="Karim Haddad", phone="0555123456", wilaya="Alger", clinic=cls.clinic
        )
        cls.other_farmer = Farmer.objects.create(
            full_name="Samir Oran", phone="0661234567", wilaya="Oran", clinic=cls.other_clinic
        )
        cls.animal = Animal.objects.create(farmer=cls.farmer, tag_number="0142", species="Bovin")
        cls.campaign = Campaign.objects.create(
            name="Campagne FMD",
            target_species="Bovin",
            start_date=cls.today - timedelta(days=5),
            end_date=cls.today + timedelta(days=25),
            status="active",
            clinic=cls.clinic,
        )
        cls.batch = MockBatch.objects.create(
            vaccine_name="FMD",
            lot_number="LOT-100",
            expiration_date=cls.today + timedelta(days=90),
            balance_doses=50,
            doses_per_vial=10,
            campaign_id=cls.campaign.pk,
        )

    def setUp(self):
        self.client.force_login(self.vet)

    def test_farmer_list_and_scoping(self):
        resp = self.client.get(reverse("farmer_list"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Karim Haddad")
        self.assertNotContains(resp, "Samir Oran")

    def test_farmer_detail_and_animal_creation(self):
        self.assertEqual(self.client.get(reverse("farmer_detail", args=[self.other_farmer.pk])).status_code, 404)
        resp = self.client.post(
            reverse("animal_create", args=[self.farmer.pk]),
            {"tag_number": "0999", "species": "Ovin", "breed": "Ouled Djellal"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Animal.objects.filter(farmer=self.farmer, tag_number="0999").exists())

    def test_vaccination_form_idempotent_submission_and_stock_deduction(self):
        sid = str(uuid.uuid4())
        payload = {
            "submission_id": sid,
            "farmer": self.farmer.pk,
            "animal": self.animal.pk,
            "campaign": self.campaign.pk,
            "batch": self.batch.pk,
            "vaccination_date": self.today.isoformat(),
            "doses": 2,
            "notes": "RAS",
        }
        resp1 = self.client.post(reverse("vaccination_create"), payload)
        self.assertEqual(resp1.status_code, 302)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.balance_doses, 48)
        self.assertEqual(MockVaccination.objects.count(), 1)
        self.assertEqual(OperationLog.objects.count(), 1)

        # Duplicate submission with same submission_id must not deduct a second time
        resp2 = self.client.post(reverse("vaccination_create"), payload)
        self.assertEqual(resp2.status_code, 302)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.balance_doses, 48)
        self.assertEqual(MockVaccination.objects.count(), 1)

    def test_batch_return_and_correction_are_idempotent(self):
        url = reverse("batch_detail", args=[self.batch.pk])
        ret_sid = str(uuid.uuid4())
        ret_data = {"action": "return", "r-submission_id": ret_sid, "r-vials": 2, "r-reason": "Unused vials returned"}
        self.assertEqual(self.client.post(url, ret_data).status_code, 302)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.balance_doses, 70)

        # Replay of the return does not add another 20 doses
        self.assertEqual(self.client.post(url, ret_data).status_code, 302)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.balance_doses, 70)

        cor_sid = str(uuid.uuid4())
        corr_data = {"action": "correction", "c-submission_id": cor_sid, "c-delta_doses": -5, "c-reason": "Broken vial"}
        self.assertEqual(self.client.post(url, corr_data).status_code, 302)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.balance_doses, 65)
        self.assertEqual(MockStockOp.objects.count(), 2)

    def test_report_view_and_csv_download(self):
        MockVaccination.objects.create(
            idempotency_key="rep-1",
            farmer_id=self.farmer.pk,
            animal_id=self.animal.pk,
            campaign_id=self.campaign.pk,
            batch=self.batch,
            vaccination_date=self.today,
            doses_administered=1,
            veterinarian_id=self.vet.pk,
        )
        resp = self.client.get(reverse("report_index"), {"campaign": self.campaign.pk, "download": "1"})
        self.assertEqual(resp.status_code, 200)
        self.assertIn("text/csv", resp["Content-Type"])
        body = resp.content.decode("utf-8-sig")
        self.assertIn("Karim Haddad", body)
        self.assertIn("LOT-100", body)

    def test_fp6_campaign_and_sample_reports(self):
        resp_sample = self.client.get(reverse("sample_fp6_report"))
        self.assertEqual(resp_sample.status_code, 200)
        self.assertContains(resp_sample, "CAMP-2026-01")

        resp_camp = self.client.get(reverse("campaign_fp6_report", args=[self.campaign.pk]))
        self.assertEqual(resp_camp.status_code, 200)
        self.assertContains(resp_camp, "Campagne FMD")
