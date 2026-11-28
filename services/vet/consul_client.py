"""Consul service discovery helper: register this service and discover/call other services."""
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
    if os.environ.get("EXPOSE_ROOT_ROUTE") == "1":
        tags.extend([
            "traefik.http.routers.{}-root.rule=PathPrefix(`/`)".format(name),
            "traefik.http.routers.{}-root.entrypoints=web".format(name),
            "traefik.http.routers.{}-root.priority=10".format(name),
        ])
    if name == "vet":
        page_paths = ("home", "farmers", "appointments", "campaigns", "vaccinations", "batches", "reports")
        page_rules = " || ".join(
            "PathPrefix(`{}/{}`)".format(prefix.rstrip("/"), path) for path in page_paths
        )
        tags.extend([
            "traefik.http.routers.vet-pages.rule={}".format(page_rules),
            "traefik.http.routers.vet-pages.entrypoints=web",
            "traefik.http.routers.vet-pages.priority=110",
            "traefik.http.routers.vet-pages.service=vet",
        ])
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


def call_service(name, path, method="GET", data=None, headers=None, timeout=5):
    """Discover `name` in Consul and perform an HTTP request to it."""
    found = discover(name)
    if found is None:
        raise ServiceDiscoveryError(f"{name} service is down or not registered in Consul")
    address, port = found
    url = f"http://{address}:{port}/{path.lstrip('/')}"
    payload = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=payload, method=method)
    req.add_header("Accept", "application/json")
    if payload is not None:
        req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        if v is not None:
            req.add_header(k, str(v))
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read()
            content_type = resp.headers.get("Content-Type", "")
            if "application/json" in content_type:
                return resp.status, json.loads(raw.decode("utf-8") or "{}")
            return resp.status, raw
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            parsed = json.loads(raw.decode("utf-8") or "{}")
        except ValueError:
            parsed = {"error": raw.decode("utf-8", errors="replace")}
        return exc.code, parsed
    except (urllib.error.URLError, OSError) as exc:
        raise ServiceDiscoveryError(f"Could not connect to {name} service at {address}:{port}: {exc}") from exc
