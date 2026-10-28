import json
import socket
import urllib.request

from django.conf import settings
from django.http import JsonResponse
from django.urls import include, path

import consul_client


def health(request):
    return JsonResponse({"status": "ok", "service": settings.SERVICE_NAME})


def whoami(request):
    return JsonResponse({"service": settings.SERVICE_NAME, "container": socket.gethostname()})


def call_accounts(request):
    """Proof of service discovery: find the accounts service in Consul and call it."""
    found = consul_client.discover("accounts")
    if found is None:
        return JsonResponse({"error": "accounts is not registered or not healthy"}, status=503)
    address, port = found
    with urllib.request.urlopen("http://{}:{}/whoami".format(address, port), timeout=3) as resp:
        answer = json.loads(resp.read())
    return JsonResponse({"asked": "accounts", "found_at": "{}:{}".format(address, port), "accounts_says": answer})


urlpatterns = [
    path("health", health),
    path("whoami", whoami),
    path("call-accounts", call_accounts),
    path("", include("vaccination.urls")),
]
