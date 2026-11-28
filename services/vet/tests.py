import os
from unittest import mock

from django.test import SimpleTestCase

import consul_client


class VetTests(SimpleTestCase):
    def test_health_is_ok(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)

    def test_registration_payload(self):
        env = {"SERVICE_NAME": "vet", "SERVICE_PORT": "8000", "SERVICE_ADDRESS": "vet"}
        with mock.patch.dict(os.environ, env):
            p = consul_client.build_registration()
        self.assertIn("traefik.http.routers.vet.rule=PathPrefix(`/vet`)", p["Tags"])
        self.assertIn(
            "traefik.http.routers.vet-pages.rule=PathPrefix(`/vet/home`) || PathPrefix(`/vet/farmers`) || PathPrefix(`/vet/appointments`) || PathPrefix(`/vet/campaigns`) || PathPrefix(`/vet/vaccinations`) || PathPrefix(`/vet/batches`) || PathPrefix(`/vet/reports`)",
            p["Tags"],
        )

    def test_call_accounts_when_not_registered(self):
        with mock.patch("consul_client.discover", return_value=None):
            r = self.client.get("/call-accounts")
        self.assertEqual(r.status_code, 503)

    def test_call_accounts_when_found(self):
        fake = mock.MagicMock()
        fake.read.return_value = b'{"service": "accounts", "container": "abc"}'
        fake.__enter__.return_value = fake
        with mock.patch("consul_client.discover", return_value=("accounts", 8000)), \
             mock.patch("urllib.request.urlopen", return_value=fake):
            r = self.client.get("/call-accounts")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["found_at"], "accounts:8000")
