"""Automated tests for Phase 2: Anicar Multi-Server Deployment Kit."""
from pathlib import Path
import unittest

import verify_cluster


KIT_DIR = Path(__file__).resolve().parent


class MultiServerDeploymentKitTests(unittest.TestCase):
    def test_compose_files_and_env_template_exist_with_required_settings(self):
        env_example = (KIT_DIR / ".env.example").read_text(encoding="utf-8")
        for key in (
            "CORE_IP=",
            "NODE_IP=",
            "NODE_NAME=",
            "SECRET_KEY=",
            "ACCOUNTS_PORT=",
            "VET_PORT=",
            "WORKER_PORT=",
            "CSRF_TRUSTED_ORIGINS=",
        ):
            self.assertIn(key, env_example)

        core = (KIT_DIR / "docker-compose.core.yml").read_text(encoding="utf-8")
        for token in ("hashicorp/consul", "rabbitmq:3-management-alpine", "traefik:v3.1", "CORE_IP", "healthcheck:"):
            self.assertIn(token, core)

        accounts = (KIT_DIR / "docker-compose.accounts.yml").read_text(encoding="utf-8")
        for token in ("db_accounts:", "ACCOUNTS_PORT", "SERVICE_ADDRESS", "CONSUL_HOST", "RABBITMQ_HOST", "NODE_NAME"):
            self.assertIn(token, accounts)

        vet = (KIT_DIR / "docker-compose.vet.yml").read_text(encoding="utf-8")
        for token in ("db_vet:", "VET_PORT", "SERVICE_ADDRESS", "CONSUL_HOST", "CSRF_TRUSTED_ORIGINS", "NODE_NAME"):
            self.assertIn(token, vet)

        worker = (KIT_DIR / "docker-compose.worker.yml").read_text(encoding="utf-8")
        for token in ("WORKER_PORT", "LISTEN_PORT", "SERVICE_ADDRESS", "CONSUL_HOST", "RABBITMQ_HOST", "NODE_NAME"):
            self.assertIn(token, worker)

        self.assertTrue((KIT_DIR / "start-node.sh").is_file())
        self.assertTrue((KIT_DIR / "start-node.ps1").is_file())

    def test_verify_cluster_all_checks_pass_with_multi_node_load_balancing(self):
        vet_probe_count = {"n": 0}

        def fake_requester(url, method="GET", body=None, headers=None, timeout=4):
            if url.endswith("/v1/status/leader"):
                return 200, "192.168.1.10:8300"
            if "/v1/health/service/accounts" in url:
                return 200, [{"Node": {"Address": "192.168.1.11"}, "Service": {"Address": "192.168.1.11", "Port": 8001}}]
            if "/v1/health/service/vet" in url:
                return 200, [
                    {"Node": {"Address": "192.168.1.12"}, "Service": {"Address": "192.168.1.12", "Port": 8002}},
                    {"Node": {"Address": "192.168.1.14"}, "Service": {"Address": "192.168.1.14", "Port": 8002}},
                ]
            if "/v1/health/service/worker" in url:
                return 200, [{"Node": {"Address": "192.168.1.13"}, "Service": {"Address": "192.168.1.13", "Port": 8003}}]
            if url.endswith("/accounts/health"):
                return 200, {"status": "ok", "service": "accounts"}
            if url.endswith("/vet/health"):
                return 200, {"status": "ok", "service": "vet"}
            if url.endswith("/worker/health"):
                return 200, {"status": "ok", "service": "worker", "broker_connected": True}
            if url.endswith("/vet/call-accounts"):
                return 200, {
                    "asked": "accounts",
                    "found_at": "192.168.1.11:8001",
                    "accounts_says": {"service": "accounts", "container": "acc-1"},
                }
            if url.endswith("/vet/whoami"):
                vet_probe_count["n"] += 1
                if vet_probe_count["n"] % 2 == 1:
                    return 200, {"service": "vet", "container": "vet-a", "node": "server-vet-1", "address": "192.168.1.12"}
                return 200, {"service": "vet", "container": "vet-b", "node": "server-vet-2", "address": "192.168.1.14"}
            if url.endswith("/accounts/whoami"):
                return 200, {"service": "accounts", "container": "acc-1", "node": "server-accounts", "address": "192.168.1.11"}
            if url.endswith("/api/overview"):
                return 200, {"rabbitmq_version": "3.13.7", "node": "rabbit@core"}
            if url.endswith("/worker/events") and method == "POST":
                return 201, {"status": "processed", "event": {"worker_node": "server-worker"}}
            raise AssertionError(f"Unexpected URL: {method} {url}")

        report = verify_cluster.verify_cluster(
            core_ip="192.168.1.10",
            lb_probes=4,
            requester=fake_requester,
        )
        self.assertTrue(report["all_ok"], report["checks"])
        self.assertEqual(report["passed"], report["total"])

        vet_lb = next(c for c in report["checks"] if c["check"].startswith("Gateway WhoAmI (vet"))
        self.assertIn("server-vet-1@192.168.1.12", vet_lb["detail"])
        self.assertIn("server-vet-2@192.168.1.14", vet_lb["detail"])

    def test_verify_cluster_reports_failures_when_services_unreachable(self):
        def failing_requester(url, method="GET", body=None, headers=None, timeout=4):
            raise OSError("Connection refused")

        report = verify_cluster.verify_cluster(
            core_ip="192.168.1.99",
            lb_probes=1,
            requester=failing_requester,
        )
        self.assertFalse(report["all_ok"])
        self.assertEqual(report["passed"], 0)

    def test_phase3_technical_report_deliverables_exist_and_pdf_valid(self):
        docs_dir = KIT_DIR.parent.parent / "docs"
        md_file = docs_dir / "TECHNICAL_REPORT.md"
        html_file = docs_dir / "TECHNICAL_REPORT.html"
        pdf_file = docs_dir / "TECHNICAL_REPORT.pdf"
        generator_file = docs_dir / "generate_technical_report_pdf.py"

        self.assertTrue(md_file.is_file())
        self.assertTrue(html_file.is_file())
        self.assertTrue(pdf_file.is_file())
        self.assertTrue(generator_file.is_file())

        md_text = md_file.read_text(encoding="utf-8")
        for section_keyword in (
            "WAMS",
            "RabbitMQ",
            "Consul",
            "Traefik",
            "Multi-Server",
            "FP6",
            "Idempotency-Key",
        ):
            self.assertIn(section_keyword, md_text)

        pdf_bytes = pdf_file.read_bytes()
        self.assertTrue(pdf_bytes.startswith(b"%PDF-1."))
        self.assertGreater(len(pdf_bytes), 2048)


if __name__ == "__main__":
    unittest.main()
