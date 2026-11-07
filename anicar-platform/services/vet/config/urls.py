import json
import socket
import urllib.request

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.http import JsonResponse
from django.shortcuts import redirect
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
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("api/registry/", include("registry.urls")),
    path("api/vet/", include("mock_vet_api.urls")),
    path("vet/", include("vetpages.urls")),
    path("", include("vaccination.urls")),
    path("", lambda request: redirect("farmer_list")),
]
