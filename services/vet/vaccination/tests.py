from django.test import TestCase

from registry.models import Campaign, Census, CensusLine, Clinic, Farmer

from .models import CampaignStock, Vaccination, VaccinationCorrection, VaccineBatch, VialReturn


class VaccinationApiTests(TestCase):
    def setUp(self):
        self.campaign_id = 101
        response = self.client.post(
            "/batches",
            data={
                "campaign_id": self.campaign_id,
                "batch_number": "LOT-001",
                "vial_count": 2,
                "doses_per_vial": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.batch_id = response.json()["id"]

    def vaccinate(self, animal_id):
        return self.client.post(
            "/vaccinations",
            data={"batch_id": self.batch_id, "farmer_id": 42, "animal_id": animal_id},
            content_type="application/json",
        )

    def close_campaign(self, empty=0, unused=2, broken=0, lost=0, campaign_id=None):
        campaign_id = campaign_id or self.campaign_id
        return self.client.post(
            "/campaigns/{}/close".format(campaign_id),
            data={
                "returns": [
                    {
                        "batch_id": self.batch_id,
                        "empty_vials": empty,
                        "unused_vials": unused,
                        "broken_vials": broken,
                        "lost_vials": lost,
                    }
                ]
            },
            content_type="application/json",
        )

    def test_create_campaign_and_batch(self):
        self.assertEqual(CampaignStock.objects.count(), 1)
        self.assertEqual(CampaignStock.objects.get().campaign_id, self.campaign_id)
        self.assertEqual(VaccineBatch.objects.get(pk=self.batch_id).doses_presented, 4)

    def test_vaccination_consumes_one_dose_and_updates_computed_balance(self):
        response = self.vaccinate("animal-1")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["doses_remaining"], 3)
        batch = VaccineBatch.objects.get(pk=self.batch_id)
        self.assertEqual(batch.doses_administered, 1)
        self.assertEqual(batch.doses_remaining, 3)

    def test_same_animal_cannot_be_vaccinated_twice_in_campaign(self):
        self.assertEqual(self.vaccinate("animal-1").status_code, 201)
        response = self.vaccinate("animal-1")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Vaccination.objects.count(), 1)

    def test_cannot_administer_more_doses_than_presented(self):
        for animal in ("animal-1", "animal-2", "animal-3", "animal-4"):
            self.assertEqual(self.vaccinate(animal).status_code, 201)
        response = self.vaccinate("animal-5")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(VaccineBatch.objects.get(pk=self.batch_id).doses_remaining, 0)

    def test_invalid_dose_count_is_rejected(self):
        response = self.client.post(
            "/batches",
            data={
                "campaign_id": self.campaign_id,
                "batch_number": "LOT-BAD",
                "vial_count": 0,
                "doses_per_vial": 2,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)

    def test_valid_vial_returns_close_campaign(self):
        self.assertEqual(self.vaccinate("animal-1").status_code, 201)
        response = self.close_campaign(empty=1, unused=1)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], CampaignStock.Status.CLOSED)
        self.assertEqual(VialReturn.objects.get(batch_id=self.batch_id).total_vials, 2)

    def test_return_counts_must_account_for_every_vial(self):
        response = self.close_campaign(empty=1, unused=0)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            CampaignStock.objects.get(campaign_id=self.campaign_id).status,
            CampaignStock.Status.OPEN,
        )
        self.assertFalse(VialReturn.objects.exists())

    def test_broken_and_lost_vials_are_recorded_separately(self):
        response = self.close_campaign(unused=0, broken=1, lost=1)
        self.assertEqual(response.status_code, 200)
        vial_return = VialReturn.objects.get(batch_id=self.batch_id)
        self.assertEqual((vial_return.broken_vials, vial_return.lost_vials), (1, 1))

    def test_unused_vials_do_not_change_computed_dose_balance(self):
        response = self.close_campaign(unused=2)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(VaccineBatch.objects.get(pk=self.batch_id).doses_remaining, 4)

    def test_correction_reverses_a_vaccination_without_deleting_it(self):
        vaccination_id = self.vaccinate("animal-1").json()["id"]
        response = self.client.post(
            "/vaccinations/{}/corrections".format(vaccination_id),
            data={"dose_delta": -1, "reason": "Duplicate entry recorded in error"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["doses_remaining"], 4)
        self.assertEqual(Vaccination.objects.count(), 1)
        self.assertEqual(VaccinationCorrection.objects.count(), 1)

    def test_correction_cannot_reduce_effective_doses_below_zero(self):
        vaccination_id = self.vaccinate("animal-1").json()["id"]
        endpoint = "/vaccinations/{}/corrections".format(vaccination_id)
        correction = {"dose_delta": -1, "reason": "Reverse"}
        self.assertEqual(
            self.client.post(endpoint, data=correction, content_type="application/json").status_code,
            201,
        )
        response = self.client.post(endpoint, data=correction, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(VaccinationCorrection.objects.count(), 1)

    def test_correction_requires_reason_and_unit_dose_delta(self):
        vaccination_id = self.vaccinate("animal-1").json()["id"]
        response = self.client.post(
            "/vaccinations/{}/corrections".format(vaccination_id),
            data={"dose_delta": 2, "reason": "Invalid amount"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(VaccinationCorrection.objects.count(), 0)

    def test_correction_can_reinstate_a_reversed_record(self):
        vaccination_id = self.vaccinate("animal-1").json()["id"]
        endpoint = "/vaccinations/{}/corrections".format(vaccination_id)
        for delta, reason in ((-1, "Reverse in error"), (1, "Restore original record")):
            response = self.client.post(
                endpoint,
                data={"dose_delta": delta, "reason": reason},
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 201)
        self.assertEqual(VaccineBatch.objects.get(pk=self.batch_id).doses_remaining, 3)
        self.assertEqual(VaccinationCorrection.objects.count(), 2)

    def test_closed_campaign_rejects_new_vaccinations(self):
        self.assertEqual(self.close_campaign(unused=2).status_code, 200)
        response = self.vaccinate("animal-1")
        self.assertEqual(response.status_code, 400)

    def test_batch_and_vaccination_use_external_registry_ids(self):
        response = self.vaccinate("census-line-9")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["campaign_id"], self.campaign_id)
        self.assertEqual(response.json()["farmer_id"], 42)
        self.assertEqual(
            self.client.get("/campaigns/{}".format(self.campaign_id)).json()["campaign_id"],
            self.campaign_id,
        )

    def test_campaign_is_not_created_by_the_vaccination_api(self):
        response = self.client.post(
            "/campaigns",
            data={"name": "Registry-owned campaign"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 405)

    def test_close_unknown_campaign_returns_not_found(self):
        response = self.close_campaign(campaign_id=999)
        self.assertEqual(response.status_code, 404)

    def test_api_does_not_allow_deleting_vaccination_history(self):
        vaccination_id = self.vaccinate("animal-1").json()["id"]
        response = self.client.delete("/vaccinations/{}".format(vaccination_id))
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Vaccination.objects.filter(pk=vaccination_id).exists())

    def test_cannot_vaccinate_above_census_presented_count(self):
        clinic = Clinic.objects.create(name="Clinic Census", wilaya="Alger")
        farmer = Farmer.objects.create(
            id=42,
            full_name="Karim",
            phone="0555123456",
            wilaya="Alger",
            clinic=clinic,
        )
        camp = Campaign.objects.create(
            id=self.campaign_id,
            name="FMD",
            target_species="Bovin",
            start_date="2026-03-01",
            end_date="2026-03-31",
            clinic=clinic,
        )
        census = Census.objects.create(farmer=farmer, campaign=camp)
        CensusLine.objects.create(
            census=census,
            species="Bovin",
            target_count=5,
            presented_count=2,
        )
        self.assertEqual(self.vaccinate("animal-1").status_code, 201)
        self.assertEqual(self.vaccinate("animal-2").status_code, 201)
        over_presented = self.vaccinate("animal-3")
        self.assertEqual(over_presented.status_code, 400)
        self.assertIn("presented", over_presented.json()["error"])

