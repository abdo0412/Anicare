import os
import unittest
from unittest import mock

from django.test import TestCase

import consul_client
from reports.calculations import (
    batch_balance,
    campaign_balance,
    format_percent,
    percent,
    species_results,
)
from reports.models import StoredReport


class PercentTests(unittest.TestCase):
    def test_normal(self):
        self.assertAlmostEqual(percent(850, 1000), 85.0)

    def test_zero_denominator_gives_none(self):
        self.assertIsNone(percent(5, 0))
        self.assertEqual(format_percent(None), "-")

    def test_format(self):
        self.assertEqual(format_percent(70.8333), "70.8 %")


class SpeciesResultsTests(unittest.TestCase):
    ROWS = [
        {"species": "Cattle", "target": 1200, "presented": 1100, "vaccinated": 850},
        {"species": "Sheep", "target": 3400, "presented": 3100, "vaccinated": 2900},
    ]

    def test_not_vaccinated_and_total(self):
        rows = species_results(self.ROWS)
        self.assertEqual(rows[0]["not_vaccinated"], 250)
        total = rows[-1]
        self.assertEqual(total["species"], "TOTAL")
        self.assertEqual((total["target"], total["presented"], total["vaccinated"]), (4600, 4200, 3750))
        self.assertEqual(total["not_vaccinated"], 450)

    def test_coverage_basis(self):
        by_target = species_results(self.ROWS, basis="target")
        by_presented = species_results(self.ROWS, basis="presented")
        self.assertEqual(by_target[0]["coverage"], "70.8 %")
        self.assertEqual(by_presented[0]["coverage"], "77.3 %")

    def test_vaccinated_more_than_presented_is_an_error(self):
        bad = [{"species": "Cattle", "target": 10, "presented": 5, "vaccinated": 6}]
        with self.assertRaises(ValueError):
            species_results(bad)


class BalanceTests(unittest.TestCase):
    BATCH = {
        "vaccine": "V",
        "batch_no": "L1",
        "expiry": "",
        "vials_received": 100,
        "doses_per_vial": 10,
        "doses_used": 850,
        "sealed_returned": 8,
        "empty_returned": 85,
        "broken_lost": 2,
        "counted_remaining": 130,
    }

    def test_expected_remaining(self):
        b = batch_balance(self.BATCH)
        self.assertEqual(b["total_received"], 1000)
        self.assertEqual(b["expected_remaining"], 130)
        self.assertEqual(b["discrepancy"], 0)

    def test_empty_and_sealed_vials_are_not_subtracted(self):
        a = batch_balance(self.BATCH)
        b = batch_balance({**self.BATCH, "empty_returned": 0, "sealed_returned": 0})
        self.assertEqual(a["expected_remaining"], b["expected_remaining"])

    def test_discrepancy_sign(self):
        b = batch_balance({**self.BATCH, "counted_remaining": 129})
        self.assertEqual(b["discrepancy"], -1)

    def test_no_count_yet(self):
        b = batch_balance({**self.BATCH, "counted_remaining": None})
        self.assertIsNone(b["discrepancy"])

    def test_campaign_totals(self):
        other = {**self.BATCH, "batch_no": "L2", "counted_remaining": 129}
        total = campaign_balance([self.BATCH, other])
        self.assertEqual(total["expected_remaining"], 260)
        self.assertEqual(total["counted_remaining"], 259)
        self.assertEqual(total["discrepancy"], -1)


class ReportMicroserviceIntegrationTests(TestCase):
    MOCK_VET_PAYLOAD = {
        "campaign": {
            "id": 7,
            "name": "Campagne Anti-Aphteuse 2026",
            "wilaya": "Alger",
            "location": "Dar El Beida",
            "start_date": "01/10/2026",
            "end_date": "31/12/2026",
            "status": "active",
            "status_display": "Active",
            "clinic_name": "Clinique Vétérinaire d'Alger",
            "responsible": "Dr. Amina Benali",
        },
        "species_rows": [
            {"species": "Cattle", "target": 50, "presented": 45, "vaccinated": 40},
            {"species": "Sheep", "target": 120, "presented": 100, "vaccinated": 95},
        ],
        "batches": [
            {
                "vaccine": "Anti-Aphteux",
                "batch_no": "LOT-FMD-2026-A",
                "expiry": "30/06/2027",
                "vials_received": 20,
                "doses_per_vial": 10,
                "doses_used": 135,
                "sealed_returned": 5,
                "empty_returned": 14,
                "broken_lost": 1,
                "counted_remaining": 55,
            }
        ],
        "holders": [
            {
                "farmer_id": 1,
                "farmer_name": "Kamel Boudiaf",
                "wilaya": "Alger",
                "phone": "+213661102030",
                "presented_count": 45,
                "vaccinated_count": 40,
                "doses_administered": 40,
                "batch_numbers": "LOT-FMD-2026-A",
                "animal_tags": "DZ-16-001, DZ-16-002",
            }
        ],
    }

    def test_health_and_consul_registration(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["service"], "reports")

        env = {"SERVICE_NAME": "reports", "SERVICE_PORT": "8000", "SERVICE_ADDRESS": "reports"}
        with mock.patch.dict(os.environ, env):
            p = consul_client.build_registration()
        self.assertEqual(p["Name"], "reports")
        self.assertIn("traefik.http.routers.reports.rule=PathPrefix(`/reports`)", p["Tags"])

    @mock.patch("consul_client.call_service")
    def test_fetches_from_vet_via_consul_renders_arabic_pdf_with_annex1_and_stores_copy(self, mock_call):
        mock_call.return_value = (200, self.MOCK_VET_PAYLOAD)

        # 1. Request HTML preview to verify Arabic labels + Annex 1 holder list + stamp/signature boxes
        r_html = self.client.get("/campaigns/7?format=html")
        self.assertEqual(r_html.status_code, 200)
        html_text = r_html.content.decode("utf-8")
        self.assertIn("التقرير الرسمي لحملة التلقيح البيطري", html_text)
        self.assertIn("الملحق 1: قائمة المربين والحائزين", html_text)
        self.assertIn("Kamel Boudiaf", html_text)
        self.assertIn("الختم الرسمي", html_text)

        # 2. Request PDF and verify StoredReport copy saved in reports database
        r_pdf = self.client.get("/campaigns/7?format=pdf")
        self.assertEqual(r_pdf.status_code, 200)
        self.assertEqual(r_pdf["Content-Type"], "application/pdf")
        self.assertTrue(r_pdf.content.startswith(b"%PDF-"))

        stored = StoredReport.objects.filter(campaign_id=7).first()
        self.assertIsNotNone(stored)
        self.assertEqual(stored.campaign_name, "Campagne Anti-Aphteuse 2026")
        self.assertEqual(stored.holders_count, 1)
        self.assertTrue(bytes(stored.pdf_bytes).startswith(b"%PDF-"))

        # 3. Stored copy can be retrieved from /stored/<id>
        r_stored = self.client.get(f"/stored/{stored.id}")
        self.assertEqual(r_stored.status_code, 200)
        self.assertEqual(r_stored["Content-Type"], "application/pdf")

    @mock.patch("consul_client.call_service")
    def test_clear_error_message_when_vet_service_is_down(self, mock_call):
        mock_call.side_effect = consul_client.ServiceDiscoveryError("vet service is down or not registered in Consul")

        r = self.client.get("/campaigns/7")
        self.assertEqual(r.status_code, 503)
        data = r.json()
        self.assertEqual(data["error"], "service_unavailable")
        self.assertEqual(data["service"], "vet")
        self.assertIn("Vet service is down", data["message"])

    def test_async_campaign_report_enqueues_rabbitmq_job(self):
        r = self.client.post("/async/campaigns/7?basis=presented&lang=ar")
        self.assertEqual(r.status_code, 202)
        data = r.json()
        self.assertTrue(data["queued"])
        self.assertEqual(data["campaign_id"], 7)
        self.assertEqual(data["queue"], "reports.pdf_jobs")
        self.assertTrue(data["event"].get("event_id"))
