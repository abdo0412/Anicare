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
from registry.permissions import is_admin, is_farmer
from vetpages import admin_views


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


def home_redirect(request):
    if request.user.is_authenticated and is_admin(request.user):
        return redirect("admin_dashboard")
    if request.user.is_authenticated and is_farmer(request.user):
        return redirect("farmer_booklet")
    return redirect("farmer_list")


urlpatterns = [
    path("health", health),
    path("whoami", whoami),
    path("call-accounts", call_accounts),
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("login/", auth_views.LoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", admin_views.register_request_view, name="register"),
    path("post-login/", admin_views.post_login, name="post_login"),
    path("admin-portal/", admin_views.admin_dashboard, name="admin_dashboard"),
    path("admin-portal/registrations/", admin_views.admin_registrations, name="admin_registrations"),
    path("admin-portal/users/", admin_views.admin_users, name="admin_users"),
    path("admin-portal/clinics/", admin_views.admin_clinics, name="admin_clinics"),
    path("admin-portal/status/", admin_views.admin_platform_status, name="admin_platform_status"),
    path("farmer/", admin_views.farmer_booklet, name="farmer_home"),
    path("farmer/booklet/", admin_views.farmer_booklet, name="farmer_booklet"),
    path("farmer/profile/", admin_views.farmer_profile, name="farmer_profile"),
    path("api/registry/", include("registry.urls")),
    path("api/vet/", include("mock_vet_api.urls")),
    path("vet/", include("vetpages.urls")),
    path("", include("vaccination.urls")),
    path("", home_redirect),
]
