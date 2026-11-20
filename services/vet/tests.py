import os
from unittest import mock

from django.test import SimpleTestCase

import amqp_client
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

    def test_amqp_publish_local_fallback_and_broker_status(self):
        amqp_client.RECENT_EVENTS.clear()
        with mock.patch.dict(os.environ, {"ANICARE_DISABLE_AMQP_NETWORK": "1"}):
            ev = amqp_client.publish_event(
                "vaccination.recorded",
                {"animal_id": 42, "batch_id": 7, "doses": 1, "balance_after": 15},
            )
            self.assertEqual(ev["delivery"], "local_buffer")
            self.assertIn("animal #42", ev["summary"])

            fake_worker = mock.MagicMock()
            fake_worker.read.return_value = (
                b'{"events": [{"event_id": "worker-ev-1", "event_type": "account.registered", '
                b'"source": "accounts", "payload": {"username": "vet2", "role": "VET", "status": "pending"}, '
                b'"delivery": "rabbitmq", "timestamp": "2026-11-20T12:00:00+00:00"}]}'
            )
            fake_worker.__enter__.return_value = fake_worker
            with mock.patch("urllib.request.urlopen", return_value=fake_worker):
                status = amqp_client.broker_status(worker_endpoint="worker:8000")

        self.assertFalse(status["reachable"])
        event_ids = [e["event_id"] for e in status["recent_events"]]
        self.assertIn("worker-ev-1", event_ids)
        self.assertIn(ev["event_id"], event_ids)
