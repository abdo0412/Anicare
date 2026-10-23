import os
from unittest import mock

from django.test import SimpleTestCase

import consul_client


class AccountsTests(SimpleTestCase):
    def test_health_is_ok(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["status"], "ok")

    def test_registration_payload(self):
        env = {"SERVICE_NAME": "accounts", "SERVICE_PORT": "8000", "SERVICE_ADDRESS": "accounts"}
        with mock.patch.dict(os.environ, env):
            p = consul_client.build_registration()
        self.assertEqual(p["Name"], "accounts")
        self.assertEqual(p["Check"]["HTTP"], "http://accounts:8000/health")
        self.assertIn("traefik.enable=true", p["Tags"])
        self.assertIn("traefik.http.routers.accounts.rule=PathPrefix(`/accounts`)", p["Tags"])
