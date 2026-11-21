#!/usr/bin/env python3
"""Anicar Multi-Server Cluster Verification & Demo Proof Tool.

Zero-dependency (stdlib-only) verifier that proves a multi-server Anicar
deployment is healthy end-to-end:
  1. Consul leader & registered healthy instances (accounts, vet, worker)
  2. Traefik API Gateway routing (/accounts/health, /vet/health, /worker/health)
  3. Cross-server service discovery (/vet/call-accounts)
  4. Multi-node load-balancing probe (/vet/whoami, /accounts/whoami)
  5. RabbitMQ Management API connectivity & Async Worker event dispatch

Usage:
  python verify_cluster.py --core-ip 192.168.1.10
  python verify_cluster.py --core-ip 127.0.0.1 --lb-probes 6
"""
import argparse
import base64
import json
import sys
import urllib.error
import urllib.request


def http_json(url, method="GET", body=None, headers=None, timeout=4):
    """Perform an HTTP request and return (status_code, parsed_json_or_text)."""
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    for key, val in (headers or {}).items():
        req.add_header(key, val)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        try:
            return resp.status, json.loads(raw)
        except json.JSONDecodeError:
            return resp.status, raw


def verify_cluster(
    core_ip,
    consul_port=8500,
    gateway_port=8000,
    rabbitmq_http_port=15672,
    rabbitmq_user="anicare",
    rabbitmq_password="anicare_mq",
    lb_probes=4,
    requester=http_json,
):
    """Run all cluster verification checks and return a structured report dict."""
    consul_base = f"http://{core_ip}:{consul_port}"
    gateway_base = f"http://{core_ip}:{gateway_port}"
    rmq_base = f"http://{core_ip}:{rabbitmq_http_port}"

    results = []

    def record(name, ok, detail):
        results.append({"check": name, "ok": bool(ok), "detail": detail})

    # 1. Consul leader check
    try:
        status, leader = requester(f"{consul_base}/v1/status/leader")
        ok = status == 200 and bool(leader)
        record("Consul Leader", ok, f"leader={leader}")
    except Exception as exc:
        record("Consul Leader", False, str(exc))

    # 2. Consul healthy service instances
    for svc in ("accounts", "vet", "worker"):
        try:
            status, entries = requester(f"{consul_base}/v1/health/service/{svc}?passing=true")
            if status == 200 and isinstance(entries, list) and entries:
                endpoints = [
                    f"{e['Service'].get('Address') or e['Node'].get('Address')}:{e['Service']['Port']}"
                    for e in entries
                ]
                record(
                    f"Consul Service: {svc}",
                    True,
                    f"{len(endpoints)} healthy instance(s): {', '.join(endpoints)}",
                )
            else:
                record(f"Consul Service: {svc}", False, "0 healthy instances registered")
        except Exception as exc:
            record(f"Consul Service: {svc}", False, str(exc))

    # 3. Traefik Gateway health routing
    for svc in ("accounts", "vet", "worker"):
        try:
            status, payload = requester(f"{gateway_base}/{svc}/health")
            ok = status == 200 and isinstance(payload, dict) and payload.get("status") == "ok"
            record(f"Gateway -> /{svc}/health", ok, json.dumps(payload, ensure_ascii=False))
        except Exception as exc:
            record(f"Gateway -> /{svc}/health", False, str(exc))

    # 4. Cross-server service discovery (Vet -> Consul -> Accounts)
    try:
        status, payload = requester(f"{gateway_base}/vet/call-accounts")
        ok = status == 200 and isinstance(payload, dict) and "found_at" in payload
        detail = (
            f"vet discovered accounts at {payload.get('found_at')} "
            f"(container={payload.get('accounts_says', {}).get('container', '?')})"
            if ok
            else str(payload)
        )
        record("Service Discovery (vet -> accounts)", ok, detail)
    except Exception as exc:
        record("Service Discovery (vet -> accounts)", False, str(exc))

    # 5. Load-balancing / identity probe via Gateway
    for svc in ("vet", "accounts"):
        seen = set()
        errors = []
        for _ in range(max(1, lb_probes)):
            try:
                status, payload = requester(f"{gateway_base}/{svc}/whoami")
                if status == 200 and isinstance(payload, dict):
                    label = payload.get("node") or payload.get("container") or "unknown"
                    if payload.get("address"):
                        label = f"{label}@{payload['address']}"
                    seen.add(label)
            except Exception as exc:
                errors.append(str(exc))
        ok = len(seen) >= 1 and not errors
        record(
            f"Gateway WhoAmI ({svc}, {lb_probes}x)",
            ok,
            f"responded nodes={sorted(seen)}" if ok else f"errors={errors}",
        )

    # 6. RabbitMQ Management API
    try:
        token = base64.b64encode(f"{rabbitmq_user}:{rabbitmq_password}".encode("utf-8")).decode("ascii")
        status, payload = requester(
            f"{rmq_base}/api/overview",
            headers={"Authorization": f"Basic {token}"},
        )
        ok = status == 200 and isinstance(payload, dict) and "rabbitmq_version" in payload
        detail = (
            f"RabbitMQ {payload.get('rabbitmq_version')} (node={payload.get('node')})"
            if ok
            else str(payload)
        )
        record("RabbitMQ Broker", ok, detail)
    except Exception as exc:
        record("RabbitMQ Broker", False, str(exc))

    # 7. Async Worker event dispatch probe
    try:
        status, payload = requester(
            f"{gateway_base}/worker/events",
            method="POST",
            body={
                "event_type": "cluster.verify",
                "source": "verify_cluster",
                "payload": {"message": f"Multi-server cluster check against {core_ip}"},
            },
        )
        ok = status in (200, 201) and isinstance(payload, dict) and payload.get("status") == "processed"
        worker_node = payload.get("event", {}).get("worker_node", "?") if isinstance(payload, dict) else "?"
        record("Worker Async Event Probe", ok, f"processed by worker_node={worker_node}")
    except Exception as exc:
        record("Worker Async Event Probe", False, str(exc))

    passed = sum(1 for r in results if r["ok"])
    return {
        "core_ip": core_ip,
        "passed": passed,
        "total": len(results),
        "all_ok": passed == len(results),
        "checks": results,
    }


def main():
    parser = argparse.ArgumentParser(description="Verify an Anicar multi-server deployment.")
    parser.add_argument("--core-ip", default="127.0.0.1", help="IP/hostname of Server 1 (Consul/Traefik/RabbitMQ)")
    parser.add_argument("--consul-port", type=int, default=8500)
    parser.add_argument("--gateway-port", type=int, default=8000)
    parser.add_argument("--rabbitmq-http-port", type=int, default=15672)
    parser.add_argument("--rabbitmq-user", default="anicare")
    parser.add_argument("--rabbitmq-password", default="anicare_mq")
    parser.add_argument("--lb-probes", type=int, default=4)
    parser.add_argument("--json", action="store_true", help="Output raw JSON report")
    args = parser.parse_args()

    report = verify_cluster(
        core_ip=args.core_ip,
        consul_port=args.consul_port,
        gateway_port=args.gateway_port,
        rabbitmq_http_port=args.rabbitmq_http_port,
        rabbitmq_user=args.rabbitmq_user,
        rabbitmq_password=args.rabbitmq_password,
        lb_probes=args.lb_probes,
    )

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"\nAnicar Multi-Server Cluster Verification (CORE_IP={report['core_ip']})")
        print("=" * 74)
        for item in report["checks"]:
            badge = "PASS" if item["ok"] else "FAIL"
            print(f"[{badge}] {item['check']:<36} {item['detail']}")
        print("=" * 74)
        print(f"Summary: {report['passed']}/{report['total']} checks passed.\n")

    sys.exit(0 if report["all_ok"] else 1)


if __name__ == "__main__":
    main()
