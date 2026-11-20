import os
from unittest import mock

from django.test import SimpleTestCase

import amqp_client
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

    def test_amqp_publish_event_local_fallback(self):
        amqp_client.RECENT_EVENTS.clear()
        with mock.patch.dict(os.environ, {"ANICARE_DISABLE_AMQP_NETWORK": "1"}):
            ev = amqp_client.publish_event(
                "account.registered",
                {"user_id": 1, "username": "vet_test", "role": "VET", "status": "pending"},
            )
        self.assertEqual(ev["event_type"], "account.registered")
        self.assertEqual(ev["source"], "accounts")
        self.assertEqual(ev["delivery"], "local_buffer")
        self.assertEqual(amqp_client.RECENT_EVENTS[0]["event_id"], ev["event_id"])
