import json
import os
from unittest import mock

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.test import RequestFactory, TestCase

import consul_client
import token_auth
from identity.admin import AccountProfileAdmin, approve_accounts, suspend_accounts
from identity.models import AccountProfile

User = get_user_model()


class AccountsServiceTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.site = AdminSite()
        self.admin_model = AccountProfileAdmin(AccountProfile, self.site)

    def test_health_is_ok(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")
        self.assertEqual(r.json()["service"], "accounts")

    def test_registration_payload(self):
        env = {"SERVICE_NAME": "accounts", "SERVICE_PORT": "8000", "SERVICE_ADDRESS": "accounts"}
        with mock.patch.dict(os.environ, env):
            p = consul_client.build_registration()
        self.assertEqual(p["Name"], "accounts")
        self.assertEqual(p["Check"]["HTTP"], "http://accounts:8000/health")
        self.assertIn("traefik.enable=true", p["Tags"])
        self.assertIn("traefik.http.routers.accounts.rule=PathPrefix(`/accounts`)", p["Tags"])
        self.assertIn("traefik.http.routers.accounts.entrypoints=web", p["Tags"])

    def test_account_moves_through_all_four_statuses_and_enforces_login_rules(self):
        """Done when: accounts move through all four statuses (invited, pending, active, suspended),
        a pending account cannot log in, a suspended account is refused, and active issues token
        with (user_id, role, clinic_id).
        """
        # 1. Invited status: created by vet before farmer registers
        r_inv = self.client.post(
            "/invite",
            data=json.dumps({
                "full_name": "Farmer Omar",
                "phone": "+213661001122",
                "wilaya": "Alger",
                "clinic_id": 1,
                "username": "farmer_omar",
            }),
            content_type="application/json",
        )
        self.assertEqual(r_inv.status_code, 201)
        user_id = r_inv.json()["user_id"]
        self.assertEqual(r_inv.json()["status"], "invited")
        self.assertEqual(r_inv.json()["role"], "farmer")
        self.assertEqual(r_inv.json()["clinic_id"], 1)

        # Invited account cannot log in
        r_login_inv = self.client.post(
            "/login",
            data=json.dumps({"username": "farmer_omar", "password": "password123"}),
            content_type="application/json",
        )
        self.assertIn(r_login_inv.status_code, (401, 403))

        # 2. Pending status: farmer claims invited account via /register
        r_reg = self.client.post(
            "/register",
            data=json.dumps({
                "invited_user_id": user_id,
                "username": "farmer_omar",
                "password": "password123",
                "role": "farmer",
                "full_name": "Farmer Omar",
                "clinic_id": 1,
            }),
            content_type="application/json",
        )
        self.assertEqual(r_reg.status_code, 201)
        self.assertEqual(r_reg.json()["user_id"], user_id)
        self.assertEqual(r_reg.json()["status"], "pending")

        # Pending account cannot log in (403)
        r_login_pending = self.client.post(
            "/login",
            data=json.dumps({"username": "farmer_omar", "password": "password123"}),
            content_type="application/json",
        )
        self.assertEqual(r_login_pending.status_code, 403)
        self.assertEqual(r_login_pending.json()["status"], "pending")

        # 3. Active status: administrator approves account in the Django Admin
        qs = AccountProfile.objects.filter(user_id=user_id)
        approve_accounts(self.admin_model, None, qs)

        # Active account logs in and receives token with (user_id, role, clinic_id)
        r_login_active = self.client.post(
            "/login",
            data=json.dumps({"username": "farmer_omar", "password": "password123"}),
            content_type="application/json",
        )
        self.assertEqual(r_login_active.status_code, 200)
        token = r_login_active.json()["token"]
        claims = token_auth.decode_token(token)
        self.assertEqual(claims["user_id"], user_id)
        self.assertEqual(claims["role"], "farmer")
        self.assertEqual(claims["clinic_id"], 1)
        self.assertEqual(claims["status"], "active")

        # Token verifies cleanly
        r_verify = self.client.get("/verify", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(r_verify.status_code, 200)
        self.assertTrue(r_verify.json()["valid"])

        # 4. Suspended status: administrator suspends account in Django Admin
        suspend_accounts(self.admin_model, None, qs)

        # Suspended account is refused on login AND token verification
        r_login_susp = self.client.post(
            "/login",
            data=json.dumps({"username": "farmer_omar", "password": "password123"}),
            content_type="application/json",
        )
        self.assertEqual(r_login_susp.status_code, 403)
        self.assertEqual(r_login_susp.json()["status"], "suspended")

        r_verify_susp = self.client.get("/verify", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(r_verify_susp.status_code, 403)
        self.assertFalse(r_verify_susp.json()["valid"])

    def test_shared_token_check_refuses_missing_invalid_or_unauthorized_requests(self):
        """Every service uses require_token to refuse requests without a valid active token."""
        @token_auth.require_token(roles=["veterinarian", "administrator"])
        def protected_vet_endpoint(request):
            return JsonResponse({"ok": True, "user_id": request.token_claims["user_id"]})

        # Missing token -> 401
        req1 = self.factory.get("/protected")
        resp1 = protected_vet_endpoint(req1)
        self.assertEqual(resp1.status_code, 401)

        # Tampered token -> 401
        req2 = self.factory.get("/protected", HTTP_AUTHORIZATION="Bearer invalid.token.value")
        resp2 = protected_vet_endpoint(req2)
        self.assertEqual(resp2.status_code, 401)

        # Suspended token -> 403
        suspended_token = token_auth.issue_token({
            "user_id": 10,
            "username": "vet1",
            "role": "veterinarian",
            "status": "suspended",
            "clinic_id": 1,
        })
        req3 = self.factory.get("/protected", HTTP_AUTHORIZATION=f"Bearer {suspended_token}")
        resp3 = protected_vet_endpoint(req3)
        self.assertEqual(resp3.status_code, 403)

        # Farmer trying to access vet endpoint -> 403
        farmer_token = token_auth.issue_token({
            "user_id": 20,
            "username": "farmer1",
            "role": "farmer",
            "status": "active",
            "clinic_id": 1,
        })
        req4 = self.factory.get("/protected", HTTP_AUTHORIZATION=f"Bearer {farmer_token}")
        resp4 = protected_vet_endpoint(req4)
        self.assertEqual(resp4.status_code, 403)

        # Active veterinarian -> 200
        vet_token = token_auth.issue_token({
            "user_id": 30,
            "username": "vet_active",
            "role": "veterinarian",
            "status": "active",
            "clinic_id": 1,
        })
        req5 = self.factory.get("/protected", HTTP_AUTHORIZATION=f"Bearer {vet_token}")
        resp5 = protected_vet_endpoint(req5)
        self.assertEqual(resp5.status_code, 200)
