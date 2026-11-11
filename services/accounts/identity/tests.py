import json

from django.test import TestCase


class AccountsIdentityTests(TestCase):
    def _post_json(self, path, payload):
        return self.client.post(path, data=json.dumps(payload), content_type="application/json")

    def test_health_and_whoami(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

        w = self.client.get("/whoami")
        self.assertEqual(w.status_code, 200)
        self.assertEqual(w.json()["service"], "accounts")

    def test_register_pending_blocks_login_until_approved(self):
        reg = self._post_json(
            "/register",
            {
                "username": "dr_salim",
                "password": "secret123",
                "role": "VET",
                "full_name": "Dr. Salim Ben",
                "wilaya": "Boumerdès",
                "clinic_id": 1,
                "license_number": "DZ-VET-900",
            },
        )
        self.assertEqual(reg.status_code, 201)
        body = reg.json()
        self.assertEqual(body["status"], "pending")
        self.assertEqual(body["role"], "VET")
        user_id = body["user_id"]

        # Cannot log in while pending
        blocked = self._post_json("/login", {"username": "dr_salim", "password": "secret123"})
        self.assertEqual(blocked.status_code, 403)

        # Admin approves account
        approved = self._post_json(f"/accounts/{user_id}/status", {"status": "active", "clinic_id": 2})
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["status"], "active")
        self.assertEqual(approved.json()["clinic_id"], 2)

        # Login now succeeds and returns signed token
        login_res = self._post_json("/login", {"username": "dr_salim", "password": "secret123"})
        self.assertEqual(login_res.status_code, 200)
        token = login_res.json()["token"]
        self.assertEqual(login_res.json()["user"]["role"], "VET")

        # Verify token via Authorization header
        verify_res = self.client.get("/verify", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(verify_res.status_code, 200)
        self.assertTrue(verify_res.json()["valid"])
        self.assertEqual(verify_res.json()["claims"]["username"], "dr_salim")
        self.assertEqual(verify_res.json()["claims"]["clinic_id"], 2)

        # Suspending account invalidates verification and login
        self._post_json(f"/accounts/{user_id}/status", {"status": "suspended"})
        verify_after = self.client.get("/verify", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(verify_after.status_code, 403)

    def test_duplicate_username_rejected(self):
        self._post_json("/register", {"username": "farmer_a", "password": "password123", "role": "FARMER"})
        dup = self._post_json("/register", {"username": "farmer_a", "password": "password123", "role": "FARMER"})
        self.assertEqual(dup.status_code, 409)
