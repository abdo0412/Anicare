import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import consul_client
import worker_app


class WorkerMicroserviceTests(unittest.TestCase):
    def setUp(self):
        worker_app.PROCESSED_EVENTS.clear()
        worker_app.PROCESSED_COUNT = 0

    def test_consul_registration_payload(self):
        os.environ["SERVICE_NAME"] = "worker"
        os.environ["SERVICE_ADDRESS"] = "worker"
        os.environ["SERVICE_PORT"] = "8000"
        payload = consul_client.build_registration()
        self.assertEqual(payload["Name"], "worker")
        self.assertEqual(payload["Port"], 8000)
        self.assertIn("traefik.enable=true", payload["Tags"])
        self.assertEqual(payload["Check"]["HTTP"], "http://worker:8000/health")

    def test_process_appointment_and_vaccination_events(self):
        ev1 = worker_app.process_domain_event(
            {
                "event_type": "appointment.requested",
                "source": "vet",
                "payload": {
                    "farmer": "Karim Haddad",
                    "clinic": "Clinique Boumerdès",
                    "preferred_date": "2026-11-25",
                },
            }
        )
        self.assertEqual(ev1["event_type"], "appointment.requested")
        self.assertIn("Clinique Boumerdès", ev1["summary"])

        ev2 = worker_app.process_domain_event(
            {
                "event_type": "vaccination.recorded",
                "source": "vet",
                "payload": {
                    "animal_id": 12,
                    "batch_id": 3,
                    "doses": 1,
                    "balance_after": 8,
                },
            }
        )
        self.assertIn("ALERTE STOCK FAIBLE", ev2["summary"])

        ev3 = worker_app.process_domain_event(
            {
                "event_type": "account.registered",
                "source": "accounts",
                "payload": {
                    "username": "vet_new",
                    "role": "VET",
                    "status": "pending",
                },
            }
        )
        self.assertIn("vet_new", ev3["summary"])
        self.assertEqual(worker_app.PROCESSED_COUNT, 3)
        self.assertEqual(len(worker_app.PROCESSED_EVENTS), 3)

    def test_http_endpoints_health_whoami_and_events(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), worker_app.WorkerHTTPHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as resp:
                self.assertEqual(resp.status, 200)
                health = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(health["status"], "ok")
                self.assertEqual(health["service"], "worker")

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/whoami") as resp:
                self.assertEqual(resp.status, 200)
                whoami = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(whoami["service"], "worker")
                self.assertIn("container", whoami)

            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/events",
                data=json.dumps({
                    "event_type": "appointment.scheduled",
                    "source": "vet",
                    "payload": {"farmer": "Karim Haddad", "scheduled_date": "2026-11-26"},
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req) as resp:
                self.assertEqual(resp.status, 201)
                created = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(created["status"], "processed")
                self.assertIn("Karim Haddad", created["event"]["summary"])

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/events") as resp:
                self.assertEqual(resp.status, 200)
                listed = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(listed["processed_count"], 1)
                self.assertEqual(len(listed["events"]), 1)

            bad_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/events",
                data=b"not-json",
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(bad_req)
            self.assertEqual(ctx.exception.code, 400)
            ctx.exception.close()
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
