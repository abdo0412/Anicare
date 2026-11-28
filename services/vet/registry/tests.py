from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import Animal, Campaign, Census, CensusLine, Clinic, Farmer, VetProfile
from token_auth import issue_token

User = get_user_model()
API = "/api/registry/"


class RegistryBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.clinic_a = Clinic.objects.create(name="A", wilaya="Alger")
        cls.clinic_b = Clinic.objects.create(name="B", wilaya="Oran")
        cls.vet_a = User.objects.create_user("vet_a", password="x")
        VetProfile.objects.create(user=cls.vet_a, clinic=cls.clinic_a)
        cls.vet_b = User.objects.create_user("vet_b", password="x")
        VetProfile.objects.create(user=cls.vet_b, clinic=cls.clinic_b)
        cls.admin = User.objects.create_superuser("root", "r@x.dz", "x")
        cls.nobody = User.objects.create_user("nobody", password="x")  # logged in, but not a vet
        cls.farmer_a = Farmer.objects.create(full_name="Karim", phone="0555123456", wilaya="Alger", clinic=cls.clinic_a)
        cls.farmer_b = Farmer.objects.create(full_name="Samir", phone="0661234567", wilaya="Oran", clinic=cls.clinic_b)
        cls.animal_a = Animal.objects.create(farmer=cls.farmer_a, tag_number="1", species="Bovin")

    def as_user(self, user):
        c = APIClient()
        c.force_authenticate(user)
        return c


class FarmerApiTests(RegistryBase):
    def test_anonymous_and_non_vets_are_refused(self):
        self.assertEqual(APIClient().get(API + "farmers/").status_code, 403)
        self.assertEqual(self.as_user(self.nobody).get(API + "farmers/").status_code, 403)

    def test_vet_sees_only_own_clinic_and_response_is_paginated(self):
        r = self.as_user(self.vet_a).get(API + "farmers/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([f["id"] for f in r.json()["results"]], [self.farmer_a.id])
        self.assertIn("count", r.json())
        self.assertEqual(r.json()["results"][0]["animal_count"], 1)

    def test_other_clinics_farmer_is_404_not_403(self):
        self.assertEqual(self.as_user(self.vet_a).get(f"{API}farmers/{self.farmer_b.id}/").status_code, 404)
        self.assertEqual(self.as_user(self.vet_a).get(f"{API}farmers/9999/").status_code, 404)

    def test_search_and_filter(self):
        c = self.as_user(self.admin)
        self.assertEqual(len(c.get(API + "farmers/?q=sam").json()["results"]), 1)
        self.assertEqual(len(c.get(API + "farmers/?wilaya=Oran").json()["results"]), 1)
        self.assertEqual(len(c.get(API + "farmers/").json()["results"]), 2)

    def test_vet_create_forces_own_clinic(self):
        r = self.as_user(self.vet_a).post(API + "farmers/", {"full_name": "Nadia", "phone": "0770123456", "wilaya": "Blida",
                                                             "clinic": self.clinic_b.id}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Farmer.objects.get(pk=r.json()["id"]).clinic, self.clinic_a)

    def test_vet_cannot_move_farmer_to_other_clinic(self):
        r = self.as_user(self.vet_a).patch(f"{API}farmers/{self.farmer_a.id}/", {"clinic": self.clinic_b.id, "wilaya": "Tipaza"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.farmer_a.refresh_from_db()
        self.assertEqual((self.farmer_a.clinic, self.farmer_a.wilaya), (self.clinic_a, "Tipaza"))

    def test_validation_and_admin_needs_clinic(self):
        bad = self.as_user(self.vet_a).post(API + "farmers/", {"full_name": "X", "phone": "abc", "wilaya": "Alger"}, format="json")
        self.assertEqual(bad.status_code, 400)
        self.assertIn("phone", bad.json())
        no_clinic = self.as_user(self.admin).post(API + "farmers/", {"full_name": "X", "phone": "0770123456", "wilaya": "Alger"}, format="json")
        self.assertEqual(no_clinic.status_code, 400)

    def test_no_delete(self):
        self.assertEqual(self.as_user(self.admin).delete(f"{API}farmers/{self.farmer_a.id}/").status_code, 405)

    def test_session_writes_require_csrf(self):
        c = APIClient(enforce_csrf_checks=True)
        c.login(username="vet_a", password="x")
        r = c.post(API + "farmers/", {"full_name": "N", "phone": "0770123456", "wilaya": "Alger"}, format="json")
        self.assertEqual(r.status_code, 403)


class AnimalApiTests(RegistryBase):
    def test_cannot_attach_animal_to_foreign_or_unknown_farmer(self):
        c = self.as_user(self.vet_a)
        for fid in (self.farmer_b.id, 9999):
            r = c.post(API + "animals/", {"farmer": fid, "tag_number": "9", "species": "Ovin"}, format="json")
            self.assertEqual(r.status_code, 400)

    def test_duplicate_tag_rejected_and_listing_scoped(self):
        c = self.as_user(self.vet_a)
        self.assertEqual(c.post(API + "animals/", {"farmer": self.farmer_a.id, "tag_number": "1", "species": "Ovin"}, format="json").status_code, 400)
        Animal.objects.create(farmer=self.farmer_b, tag_number="7", species="Ovin")
        self.assertEqual([a["tag_number"] for a in c.get(API + "animals/").json()["results"]], ["1"])


class CampaignApiTests(RegistryBase):
    def payload(self, **kw):
        return {"name": "FMD", "target_species": "Bovin", "start_date": "2026-03-01", "end_date": "2026-03-31", "status": "planned", **kw}

    def test_create_validates_dates_and_stamps_clinic(self):
        c = self.as_user(self.vet_a)
        self.assertEqual(c.post(API + "campaigns/", self.payload(end_date="2026-02-01"), format="json").status_code, 400)
        r = c.post(API + "campaigns/", self.payload(), format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(Campaign.objects.get(pk=r.json()["id"]).clinic, self.clinic_a)

    def test_only_owner_clinic_or_admin_can_edit(self):
        camp = Campaign.objects.create(name="C", start_date="2026-01-01", end_date="2026-01-31", clinic=self.clinic_a)
        url = f"{API}campaigns/{camp.id}/"
        self.assertEqual(self.as_user(self.vet_b).patch(url, {"status": "active"}, format="json").status_code, 403)
        self.assertEqual(self.as_user(self.vet_a).patch(url, {"status": "active"}, format="json").status_code, 200)
        shared = Campaign.objects.create(name="National", start_date="2026-01-01", end_date="2026-01-31")
        self.assertEqual(self.as_user(self.vet_a).patch(f"{API}campaigns/{shared.id}/", {"status": "active"}, format="json").status_code, 403)
        self.assertEqual(self.as_user(self.admin).patch(f"{API}campaigns/{shared.id}/", {"status": "active"}, format="json").status_code, 200)

    def test_filters_and_stable_ids(self):
        a = Campaign.objects.create(name="A", start_date="2026-01-01", end_date="2026-01-31", status="active")
        Campaign.objects.create(name="B", start_date="2026-05-01", end_date="2026-05-31", status="planned")
        r = self.as_user(self.vet_a).get(API + "campaigns/?status=active").json()["results"]
        self.assertEqual([x["id"] for x in r], [a.id])


class ClinicAndLookupTests(RegistryBase):
    def test_vet_sees_only_own_clinic_and_cannot_create(self):
        c = self.as_user(self.vet_a)
        self.assertEqual([x["id"] for x in c.get(API + "clinics/").json()["results"]], [self.clinic_a.id])
        self.assertEqual(c.post(API + "clinics/", {"name": "New"}, format="json").status_code, 403)
        self.assertEqual(self.as_user(self.admin).post(API + "clinics/", {"name": "New"}, format="json").status_code, 201)

    @override_settings(REGISTRY_SERVICE_TOKEN="s3cret")
    def test_service_lookup_needs_token_and_hides_private_data(self):
        url = f"{API}lookup/farmers/{self.farmer_a.id}/"
        self.assertEqual(APIClient().get(url).status_code, 403)
        self.assertEqual(APIClient().get(url, HTTP_AUTHORIZATION="Bearer wrong").status_code, 403)
        r = APIClient().get(url, HTTP_AUTHORIZATION="Bearer s3cret")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("phone", r.json())
        self.assertNotIn("email", r.json())
        self.assertEqual(APIClient().get(f"{API}lookup/farmers/9999/", HTTP_AUTHORIZATION="Bearer s3cret").status_code, 404)
        self.assertEqual(APIClient().get(f"{API}lookup/animals/{self.animal_a.id}/", HTTP_AUTHORIZATION="Bearer s3cret").json()["farmer_id"], self.farmer_a.id)

    @override_settings(REGISTRY_SERVICE_TOKEN="")
    def test_lookup_disabled_without_configured_token(self):
        self.assertEqual(APIClient().get(f"{API}lookup/farmers/{self.farmer_a.id}/", HTTP_AUTHORIZATION="Bearer ").status_code, 403)


class CensusAndInvitedFarmerTests(RegistryBase):
    def test_invited_farmer_creation_and_linking_to_accounts_user_id(self):
        c = self.as_user(self.vet_a)
        res = c.post(
            API + "farmers/",
            {"full_name": "Invited Farmer", "phone": "0770998877", "wilaya": "Alger"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["invitation_status"], "invited")
        self.assertIsNone(res.json()["accounts_user_id"])
        farmer_id = res.json()["id"]

        link_res = c.post(
            f"{API}farmers/{farmer_id}/link-account/",
            {"accounts_user_id": 42},
            format="json",
        )
        self.assertEqual(link_res.status_code, 200)
        self.assertEqual(link_res.json()["invitation_status"], "active")
        self.assertEqual(link_res.json()["accounts_user_id"], 42)

    def test_census_and_census_line_crud_and_validation(self):
        c = self.as_user(self.vet_a)
        camp = Campaign.objects.create(
            name="PPR 2026",
            target_species="Ovin",
            start_date="2026-04-01",
            end_date="2026-04-30",
            clinic=self.clinic_a,
        )
        res = c.post(
            API + "censuses/",
            {
                "farmer": self.farmer_a.id,
                "campaign": camp.id,
                "notes": "Spring herd count",
                "lines": [
                    {"species": "Ovin", "target_count": 25, "presented_count": 20},
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        census_id = res.json()["id"]
        self.assertEqual(len(res.json()["lines"]), 1)
        self.assertEqual(res.json()["lines"][0]["presented_count"], 20)

        # Reject presented_count > target_count
        bad_line = c.post(
            API + "census-lines/",
            {"census": census_id, "species": "Bovin", "target_count": 5, "presented_count": 8},
            format="json",
        )
        self.assertEqual(bad_line.status_code, 400)

        # List & search censuses
        list_res = c.get(f"{API}censuses/?farmer={self.farmer_a.id}")
        self.assertEqual(list_res.status_code, 200)
        self.assertEqual(list_res.json()["count"], 1)

    @mock.patch("consul_client.discover", return_value=None)
    def test_farmer_cannot_read_another_farmers_booklet(self, _mock_disc):
        self.farmer_a.accounts_user_id = 501
        self.farmer_a.save(update_fields=["accounts_user_id"])
        self.farmer_b.accounts_user_id = 502
        self.farmer_b.save(update_fields=["accounts_user_id"])

        token_farmer_a = issue_token(
            {
                "user_id": 501,
                "role": "farmer",
                "clinic_id": self.clinic_a.id,
                "status": "active",
                "username": "farmer_a",
            }
        )
        client = APIClient()
        own_res = client.get(
            f"{API}booklet/{self.farmer_a.id}/",
            HTTP_AUTHORIZATION=f"Bearer {token_farmer_a}",
        )
        self.assertEqual(own_res.status_code, 200)
        self.assertEqual(own_res.json()["farmer"]["id"], self.farmer_a.id)

        other_res = client.get(
            f"{API}booklet/{self.farmer_b.id}/",
            HTTP_AUTHORIZATION=f"Bearer {token_farmer_a}",
        )
        self.assertEqual(other_res.status_code, 403)

    @override_settings(REGISTRY_SERVICE_TOKEN="s3cret")
    def test_campaign_report_data_endpoint_returns_annex1_holders(self):
        camp = Campaign.objects.create(
            name="Campagne FMD",
            target_species="Bovin",
            start_date="2026-03-01",
            end_date="2026-03-31",
            status="active",
            clinic=self.clinic_a,
        )
        census = Census.objects.create(farmer=self.farmer_a, campaign=camp)
        CensusLine.objects.create(census=census, species="Bovin", target_count=12, presented_count=10)
        res = APIClient().get(
            f"{API}campaign-report-data/{camp.id}/",
            HTTP_AUTHORIZATION="Bearer s3cret",
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["campaign"]["id"], camp.id)
        self.assertIn("annex1_holders", body)
        self.assertIn("totals", body)

