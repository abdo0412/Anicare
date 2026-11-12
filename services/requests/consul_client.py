"""Consul service discovery helper: register this service and discover/call other services.

Uses only the Python standard library so every microservice container stays lightweight.
"""
import json
import os
import socket
import time
import urllib.error
import urllib.request

CONSUL_URL = "http://{}:{}".format(
    os.environ.get("CONSUL_HOST", "localhost"), os.environ.get("CONSUL_PORT", "8500")
)


class ServiceDiscoveryError(Exception):
    """Raised when a target microservice is not registered or not healthy in Consul."""


def _call(method, path, body=None, timeout=3):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(CONSUL_URL + path, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return json.loads(raw) if raw else None


def build_registration():
    name = os.environ["SERVICE_NAME"]
    port = int(os.environ.get("SERVICE_PORT", "8000"))
    address = os.environ.get("SERVICE_ADDRESS") or socket.gethostname()
    prefix = os.environ.get("GATEWAY_PREFIX", "/" + name)
    tags = [
        "traefik.enable=true",
        "traefik.http.routers.{}.rule=PathPrefix(`{}`)".format(name, prefix),
        "traefik.http.routers.{}.entrypoints=web".format(name),
        "traefik.http.routers.{}.priority=100".format(name),
        "traefik.http.middlewares.{}-strip.stripprefix.prefixes={}".format(name, prefix),
        "traefik.http.routers.{}.middlewares={}-strip".format(name, name),
    ]
    return {
        "ID": "{}-{}-{}".format(name, address, port),
        "Name": name,
        "Address": address,
        "Port": port,
        "Tags": tags,
        "Check": {
            "HTTP": "http://{}:{}/health".format(address, port),
            "Interval": "10s",
            "Timeout": "3s",
            "DeregisterCriticalServiceAfter": "1m",
        },
    }


def register(retries=30, delay=2):
    payload = build_registration()
    for attempt in range(1, retries + 1):
        try:
            _call("PUT", "/v1/agent/service/register", payload)
            print("registered in Consul as", payload["ID"], flush=True)
            return payload["ID"]
        except (urllib.error.URLError, OSError) as exc:
            print("Consul not ready (attempt {}): {}".format(attempt, exc), flush=True)
            time.sleep(delay)
    raise SystemExit("could not register in Consul")


def discover(name):
    """Return (address, port) of one healthy instance of `name`, or None."""
    try:
        entries = _call("GET", "/v1/health/service/{}?passing=true".format(name))
    except (urllib.error.URLError, OSError, ValueError):
        return None
    if not entries:
        return None
    service = entries[0]["Service"]
    address = service.get("Address") or entries[0]["Node"]["Address"]
    return address, service["Port"]
