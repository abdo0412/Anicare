import json
import os
from unittest import mock

from django.test import TestCase

import consul_client
import token_auth


class RequestsServiceTests(TestCase):
    def setUp(self):
        self.farmer1_token = token_auth.issue_token({
            "user_id": 101,
            "username": "farmer_kamel",
            "full_name": "Kamel Boudiaf",
            "role": "farmer",
            "status": "active",
            "clinic_id": 1,
            "farmer_id": 1,
        })
        self.farmer2_token = token_auth.issue_token({
            "user_id": 102,
            "username": "farmer_rachid",
            "full_name": "Rachid Mansouri",
            "role": "farmer",
            "status": "active",
            "clinic_id": 1,
            "farmer_id": 2,
        })
        self.vet_token = token_auth.issue_token({
            "user_id": 201,
            "username": "vet_alger",
            "full_name": "Dr. Amina Benali",
            "role": "veterinarian",
            "status": "active",
            "clinic_id": 1,
        })
        self.suspended_token = token_auth.issue_token({
            "user_id": 103,
            "username": "farmer_susp",
            "role": "farmer",
            "status": "suspended",
            "clinic_id": 1,
        })

    def test_health_and_registration_payload(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["service"], "requests")

        env = {"SERVICE_NAME": "requests", "SERVICE_PORT": "8000", "SERVICE_ADDRESS": "requests"}
        with mock.patch.dict(os.environ, env):
            p = consul_client.build_registration()
        self.assertEqual(p["Name"], "requests")
        self.assertIn("traefik.http.routers.requests.rule=PathPrefix(`/requests`)", p["Tags"])

    def test_farmer_creates_case_and_sees_status_updates(self):
        # 1. Farmer 1 creates a Case
        r_create = self.client.post(
            "/cases",
            data=json.dumps({
                "farmer_id": 1,
                "clinic_id": 1,
                "animal_tag": "DZ-16-001",
                "species": "Cattle",
                "request_type": "visit",
                "subject": "Routine herd check",
                "description": "Need pre-campaign inspection for 12 cattle.",
                "preferred_date": "2026-11-20",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.farmer1_token}",
        )
        self.assertEqual(r_create.status_code, 201)
        case_data = r_create.json()
        case_id = case_data["id"]
        self.assertEqual(case_data["status"], "open")
        self.assertEqual(len(case_data["updates"]), 1)

        # 2. Veterinarian adds a CaseUpdate and transitions status to 'scheduled'
        r_update = self.client.post(
            f"/cases/{case_id}/updates",
            data=json.dumps({
                "message": "Scheduled visit for 20 Nov at 09:00.",
                "new_status": "scheduled",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.vet_token}",
        )
        self.assertEqual(r_update.status_code, 201)
        self.assertEqual(r_update.json()["case"]["status"], "scheduled")
        self.assertEqual(len(r_update.json()["case"]["updates"]), 2)

        # 3. Farmer 1 reads their case and sees the new status & update
        r_detail = self.client.get(
            f"/cases/{case_id}",
            HTTP_AUTHORIZATION=f"Bearer {self.farmer1_token}",
        )
        self.assertEqual(r_detail.status_code, 200)
        self.assertEqual(r_detail.json()["status"], "scheduled")

    def test_access_control_farmer_cannot_read_another_farmers_case_and_suspended_is_refused(self):
        # Farmer 1 creates a Case
        r_create = self.client.post(
            "/cases",
            data=json.dumps({
                "farmer_id": 1,
                "clinic_id": 1,
                "subject": "Private herd issue",
                "description": "Confidential veterinary request.",
            }),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.farmer1_token}",
        )
        case_id = r_create.json()["id"]

        # Farmer 2 cannot read Farmer 1's case (403 Forbidden)
        r_other = self.client.get(
            f"/cases/{case_id}",
            HTTP_AUTHORIZATION=f"Bearer {self.farmer2_token}",
        )
        self.assertEqual(r_other.status_code, 403)

        # Farmer 2's list does not include Farmer 1's case
        r_list = self.client.get(
            "/cases",
            HTTP_AUTHORIZATION=f"Bearer {self.farmer2_token}",
        )
        self.assertEqual(r_list.status_code, 200)
        self.assertEqual(len(r_list.json()["cases"]), 0)

        # Unauthenticated request is refused (401)
        r_unauth = self.client.get(f"/cases/{case_id}")
        self.assertEqual(r_unauth.status_code, 401)

        # Suspended account is refused (403)
        r_susp = self.client.get(
            "/cases",
            HTTP_AUTHORIZATION=f"Bearer {self.suspended_token}",
        )
        self.assertEqual(r_susp.status_code, 403)
