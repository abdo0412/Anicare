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

    def test_whoami_includes_multi_server_node_metadata(self):
        env = {"NODE_NAME": "server-accounts", "SERVICE_ADDRESS": "192.168.1.11"}
        with mock.patch.dict(os.environ, env):
            r = self.client.get("/whoami")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["service"], "accounts")
        self.assertEqual(data["node"], "server-accounts")
        self.assertEqual(data["address"], "192.168.1.11")

    def test_consul_discover_all_multi_server_instances(self):
        consul_entries = [
            {"Node": {"Node": "node-1", "Address": "192.168.1.11"}, "Service": {"ID": "acc-1", "Address": "192.168.1.11", "Port": 8001}},
            {"Node": {"Node": "node-2", "Address": "192.168.1.15"}, "Service": {"ID": "acc-2", "Address": "192.168.1.15", "Port": 8001}},
        ]
        with mock.patch("consul_client._call", return_value=consul_entries):
            instances = consul_client.discover_all("accounts")
            chosen = consul_client.discover("accounts")
        self.assertEqual(len(instances), 2)
        self.assertIn(chosen, [("192.168.1.11", 8001), ("192.168.1.15", 8001)])
