import json
import uuid
from datetime import date, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import translation

from mock_vet_api.models import MockBatch, MockStockOp, MockVaccination
from registry.accounts_auth import issue_local_accounts_token
from registry.models import Animal, Campaign, Clinic, Farmer, RegistrationRequest, VetAppointment, VetProfile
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

        cls.admin = User.objects.create_superuser("admin", "admin@anicar.dz", "x")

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

    def test_english_and_arabic_translations_without_french_or_loutat(self):
        resp_en = self.client.get(reverse("batch_list"), HTTP_ACCEPT_LANGUAGE="en")
        self.assertEqual(resp_en.status_code, 200)
        self.assertContains(resp_en, "Vaccine batches")
        self.assertContains(resp_en, "Farmers")

        self.client.post("/i18n/setlang/", {"language": "ar"})
        resp_ar = self.client.get(reverse("batch_list"))
        self.assertEqual(resp_ar.status_code, 200)
        self.assertContains(resp_ar, "دفعات اللقاحات")
        self.assertNotContains(resp_ar, "لوطات")
        self.assertNotContains(resp_ar, "لوط")
        self.client.post("/i18n/setlang/", {"language": "en"})

    def test_role_based_post_login_redirect(self):
        # Vet redirects to vet_home
        resp_vet = self.client.get(reverse("post_login"))
        self.assertRedirects(resp_vet, reverse("vet_home"))

        # Admin redirects to admin_dashboard
        self.client.force_login(self.admin)
        resp_admin = self.client.get(reverse("post_login"))
        self.assertRedirects(resp_admin, reverse("admin_dashboard"))

    def test_admin_workspace_and_registration_approval_workflow(self):
        # Vet cannot access admin portal
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 403)

        # Public registration request (UC-AUTH-02)
        resp_reg = self.client.post(
            reverse("register"),
            {
                "username": "dr_new",
                "password": "password123",
                "full_name": "Dr. Salim Ziani",
                "role": "vet",
                "phone": "0551122334",
                "email": "s.ziani@anicar.dz",
                "wilaya": "Alger",
                "clinic_name": "Clinique Alger",
                "license_number": "DZ-VET-999",
            },
        )
        self.assertEqual(resp_reg.status_code, 302)
        reg = RegistrationRequest.objects.get(username="dr_new")
        self.assertEqual(reg.status, RegistrationRequest.Status.PENDING)

        # Admin approves registration (UC-ADMIN-01)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin_platform_status")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin_clinics")).status_code, 200)

        resp_approve = self.client.post(
            reverse("admin_registrations"),
            {"reg_id": reg.pk, "action": "approve"},
        )
        self.assertEqual(resp_approve.status_code, 302)
        reg.refresh_from_db()
        self.assertEqual(reg.status, RegistrationRequest.Status.ACTIVE)
        self.assertTrue(User.objects.filter(username="dr_new", is_active=True).exists())

        # Admin suspends and reactivates user (UC-ADMIN-02)
        new_user = User.objects.get(username="dr_new")
        self.client.post(reverse("admin_users"), {"user_id": new_user.pk})
        new_user.refresh_from_db()
        self.assertFalse(new_user.is_active)

        self.client.post(reverse("admin_users"), {"user_id": new_user.pk})
        new_user.refresh_from_db()
        self.assertTrue(new_user.is_active)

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

    @mock.patch("consul_client.discover", return_value=None)
    def test_fp6_campaign_and_sample_reports(self, _mock_disc):
        resp_sample = self.client.get(reverse("sample_fp6_report"))
        self.assertEqual(resp_sample.status_code, 200)
        self.assertContains(resp_sample, "CAMP-2026-01")

        resp_camp = self.client.get(reverse("campaign_fp6_report", args=[self.campaign.pk]))
        self.assertEqual(resp_camp.status_code, 200)
        self.assertContains(resp_camp, "Campagne FMD")

    def test_farmer_booklet_and_profile_workspace(self):
        farmer_user = User.objects.create_user(username="farmer_karim", password="pw")
        self.farmer.user = farmer_user
        self.farmer.save(update_fields=["user"])
        MockVaccination.objects.create(
            idempotency_key="booklet-1",
            farmer_id=self.farmer.pk,
            animal_id=self.animal.pk,
            campaign_id=self.campaign.pk,
            batch=self.batch,
            vaccination_date=self.today,
            doses_administered=1,
            veterinarian_id=self.vet.pk,
        )
        self.client.force_login(farmer_user)
        # post_login routes Farmer to farmer_home
        redir = self.client.get(reverse("post_login"))
        self.assertEqual(redir.status_code, 302)
        self.assertEqual(redir.url, reverse("farmer_home"))

        booklet = self.client.get(reverse("farmer_booklet"))
        self.assertEqual(booklet.status_code, 200)
        self.assertContains(booklet, "Karim Haddad")
        self.assertContains(booklet, "0142")
        self.assertContains(booklet, "LOT-100")

        profile = self.client.get(reverse("farmer_profile"))
        self.assertEqual(profile.status_code, 200)
        self.assertContains(profile, "Clinique Alger")

    def test_two_way_ledger_sync(self):
        # 1. Create a batch via Salim's /batches REST API -> should appear in Web UI /vet/batches/
        r = self.client.post(
            "/batches",
            data=json.dumps({
                "campaign_id": self.campaign.pk,
                "batch_number": "FMD-SYNC-99",
                "vial_count": 5,
                "doses_per_vial": 10,
            }),
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 201)
        self.assertTrue(MockBatch.objects.filter(lot_number="FMD-SYNC-99", balance_doses=50).exists())

    @mock.patch("consul_client.discover", return_value=None)
    def test_accounts_bearer_token_authentication(self, _mock_disc):
        self.client.logout()
        token = issue_local_accounts_token(self.vet)
        res = self.client.get("/api/registry/farmers/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["results"]), 1)

        # Bad token is rejected
        bad = self.client.get("/api/registry/farmers/", HTTP_AUTHORIZATION="Bearer invalid-token")
        self.assertIn(bad.status_code, (401, 403))

    def test_pdf_export_for_fp6_and_farmer_booklet(self):
        fp6_pdf = self.client.get(reverse("campaign_fp6_report", args=[self.campaign.pk]), {"format": "pdf"})
        self.assertEqual(fp6_pdf.status_code, 200)
        self.assertEqual(fp6_pdf["Content-Type"], "application/pdf")
        self.assertTrue(fp6_pdf.content.startswith(b"%PDF-1."))

        farmer_user = User.objects.create_user(username="farmer_pdf", password="pw")
        self.farmer.user = farmer_user
        self.farmer.save(update_fields=["user"])
        self.client.force_login(farmer_user)
        booklet_pdf = self.client.get(reverse("farmer_booklet"), {"format": "pdf"})
        self.assertEqual(booklet_pdf.status_code, 200)
        self.assertEqual(booklet_pdf["Content-Type"], "application/pdf")
        self.assertTrue(booklet_pdf.content.startswith(b"%PDF-1."))

    def test_public_home_and_farmer_vet_appointment_booking_workflow(self):
        self.client.logout()
        home_res = self.client.get(reverse("home"), HTTP_ACCEPT_LANGUAGE="en")
        self.assertEqual(home_res.status_code, 200)
        self.assertContains(home_res, "Protect Your Livestock")

        farmer_user = User.objects.create_user(username="farmer_booking", password="pw")
        self.farmer.user = farmer_user
        self.farmer.save(update_fields=["user"])
        self.client.force_login(farmer_user)

        # Farmer adds their own animal
        add_animal = self.client.post(
            reverse("farmer_animals"),
            {"tag_number": "0777", "species": "Ovin", "breed": "Ouled Djellal"},
        )
        self.assertEqual(add_animal.status_code, 302)
        new_animal = Animal.objects.get(farmer=self.farmer, tag_number="0777")

        # Farmer books a vet visit
        book_res = self.client.post(
            reverse("farmer_appointments"),
            {
                "action": "create",
                "request_type": "vaccination",
                "clinic": self.clinic.pk,
                "animal": new_animal.pk,
                "preferred_date": (self.today + timedelta(days=3)).isoformat(),
                "reason": "Need sheep vaccination",
            },
        )
        self.assertEqual(book_res.status_code, 302)
        appt = VetAppointment.objects.get(farmer=self.farmer, animal=new_animal)
        self.assertEqual(appt.status, VetAppointment.Status.PENDING)

        # Veterinarian confirms & schedules the appointment
        self.client.force_login(self.vet)
        sched_res = self.client.post(
            reverse("vet_appointments"),
            {
                "appointment_id": appt.pk,
                "action": "schedule",
                "scheduled_date": (self.today + timedelta(days=4)).isoformat(),
                "vet_notes": "Confirmed for Thursday 10:00",
            },
        )
        self.assertEqual(sched_res.status_code, 302)
        appt.refresh_from_db()
        self.assertEqual(appt.status, VetAppointment.Status.SCHEDULED)
        self.assertTrue(appt.farmer_notified)
        self.assertEqual(appt.vet_notes, "Confirmed for Thursday 10:00")

    def test_admin_platform_status_rabbitmq_async_test_bench(self):
        admin_user = User.objects.create_superuser(username="admin_mq_test", email="a@test.dz", password="pw")
        self.client.force_login(admin_user)

        get_res = self.client.get(reverse("admin_platform_status"))
        self.assertEqual(get_res.status_code, 200)

        r1 = self.client.post(
            reverse("admin_platform_status"),
            {"action": "async_report", "campaign_id": self.campaign.pk, "lang": "ar"},
        )
        self.assertEqual(r1.status_code, 302)
        self.assertTrue(OperationLog.objects.filter(kind="async_report").exists())

        r2 = self.client.post(
            reverse("admin_platform_status"),
            {"action": "async_case_event"},
        )
        self.assertEqual(r2.status_code, 302)
        self.assertTrue(OperationLog.objects.filter(kind="async_case").exists())



