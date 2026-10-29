"""
The ONLY place where the registry talks to the Vet API / ledger.

 * The ledger is the single source of truth for doses, batch balances, corrections and vial returns.
   Nothing here (or anywhere else in this project) stores or computes a stock balance.
 * GET requests are retried once on a network failure (safe).
 * POST requests are NEVER retried automatically. Every POST carries an Idempotency-Key header;
   a person may safely re-submit with the SAME key after a timeout if the real API honours it.
"""
import requests
from django.conf import settings


class VetAPIError(Exception):
    """The API answered with a 4xx (validation, conflict...). The operation did NOT happen."""

    def __init__(self, status, payload):
        super().__init__(f"Vet API error {status}")
        self.status, self.payload = status, payload or {}

    @property
    def code(self):
        return self.payload.get("error", "")

    @property
    def field_errors(self):
        return self.payload.get("errors", {}) if isinstance(self.payload.get("errors"), dict) else {}


class VetAPIUnavailable(Exception):
    """Timeout, connection failure or 5xx. For a POST the outcome is UNKNOWN."""


class HttpTransport:
    def __init__(self, base_url, token, timeout):
        self.base_url, self.token, self.timeout = base_url.rstrip("/"), token, timeout
        self.session = requests.Session()

    def request(self, method, path, params=None, json=None, headers=None):
        h = {"Accept": "application/json", **(headers or {})}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        try:
            r = self.session.request(method, f"{self.base_url}/{path.lstrip('/')}", params=params, json=json,
                                     headers=h, timeout=self.timeout)
        except (requests.Timeout, requests.ConnectionError) as exc:
            raise VetAPIUnavailable(str(exc)) from exc
        try:
            data = r.json() if r.content else {}
        except ValueError:
            data = {"error": "invalid_response"}
        return r.status_code, data


class MockTransport:
    """In-process stand-in for local development (VET_API_MODE=mock)."""

    def request(self, method, path, params=None, json=None, headers=None):
        from mock_vet_api import ledger
        return ledger.dispatch(method, path, params, json, headers)


class VetAPIClient:
    def __init__(self, transport):
        self.transport = transport

    def _call(self, method, path, params=None, json=None, headers=None):
        attempts = 2 if method == "GET" else 1
        for attempt in range(attempts):
            try:
                status, data = self.transport.request(method, path, params, json, headers)
                break
            except VetAPIUnavailable:
                if attempt == attempts - 1:
                    raise
        if status >= 500:
            raise VetAPIUnavailable(f"HTTP {status}")
        if status >= 400:
            raise VetAPIError(status, data)
        return data

    # ---- batches (read-only balances) ----
    def list_batches(self, **filters):
        return self._call("GET", "batches", params={k: v for k, v in filters.items() if v})["results"]

    def get_batch(self, batch_id):
        return self._call("GET", f"batches/{batch_id}")

    # ---- operations that change stock: always through the API, always idempotent ----
    def create_vaccination(self, payload, idempotency_key):
        return self._call("POST", "vaccinations", json=payload, headers={"Idempotency-Key": idempotency_key})

    def return_vials(self, batch_id, vials, reason, idempotency_key):
        return self._call("POST", f"batches/{batch_id}/returns", json={"vials": vials, "reason": reason},
                          headers={"Idempotency-Key": idempotency_key})

    def correct_stock(self, batch_id, delta_doses, reason, idempotency_key):
        return self._call("POST", f"batches/{batch_id}/corrections",
                          json={"delta_doses": delta_doses, "reason": reason},
                          headers={"Idempotency-Key": idempotency_key})

    # ---- reporting source ----
    def list_vaccinations(self, **filters):
        return self._call("GET", "vaccinations", params={k: v for k, v in filters.items() if v})["results"]


def get_client():
    if settings.VET_API_MODE == "http":
        return VetAPIClient(HttpTransport(settings.VET_API_BASE_URL, settings.VET_API_TOKEN, settings.VET_API_TIMEOUT))
    return VetAPIClient(MockTransport())
