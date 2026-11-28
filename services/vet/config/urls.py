import json
import socket
import urllib.request

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.contrib.staticfiles.views import serve as staticfiles_serve
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import include, path, re_path, reverse

import consul_client
from registry.permissions import is_admin, is_farmer, is_vet_or_admin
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


class RoleAwareLoginView(auth_views.LoginView):
    """Ensure ?next= from a different role's URL never traps a newly logged-in user on a 403 page."""

    def get_success_url(self):
        next_url = self.get_redirect_url()
        user = self.request.user
        if is_farmer(user) and not is_vet_or_admin(user):
            if not next_url or next_url.startswith("/vet/") or next_url.startswith("/admin-portal/"):
                return reverse("farmer_home")
        if is_admin(user):
            if not next_url or next_url == "/vet/farmers/" or next_url == "/vet/" or next_url.startswith("/farmer/"):
                return reverse("admin_dashboard")
        if is_vet_or_admin(user) and not is_admin(user):
            if not next_url or next_url.startswith("/admin-portal/") or next_url.startswith("/farmer/"):
                return reverse("vet_home")
        return next_url or reverse("post_login")


def home_redirect(request):
    if not request.user.is_authenticated:
        return redirect("login")
    return redirect("post_login")


urlpatterns = [
    re_path(r"^static/(?P<path>.*)$", staticfiles_serve, {"insecure": True}),
    path("health", health),
    path("whoami", whoami),
    path("call-accounts", call_accounts),
    path("admin/", admin.site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
    path("login/", RoleAwareLoginView.as_view(), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", admin_views.register_request_view, name="register"),
    path("post-login/", admin_views.post_login, name="post_login"),
    path("admin-portal/", admin_views.admin_dashboard, name="admin_dashboard"),
    path("admin-portal/export-csv/", admin_views.admin_export_csv, name="admin_export_csv"),
    path("admin-portal/seed-demo/", admin_views.admin_seed_demo, name="admin_seed_demo"),
    path("admin-portal/registrations/", admin_views.admin_registrations, name="admin_registrations"),
    path("admin-portal/registrations/<int:reg_id>/certificate/", admin_views.admin_registration_certificate, name="admin_registration_certificate"),
    path("admin-portal/users/", admin_views.admin_users, name="admin_users"),
    path("admin-portal/clinics/", admin_views.admin_clinics, name="admin_clinics"),
    path("admin-portal/status/", admin_views.admin_platform_status, name="admin_platform_status"),
    path("farmer/", admin_views.farmer_home, name="farmer_home"),
    path("farmer/booklet/", admin_views.farmer_booklet, name="farmer_booklet"),
    path("farmer/animals/", admin_views.farmer_animals, name="farmer_animals"),
    path("farmer/animals/<int:animal_pk>/certificate/", admin_views.farmer_animal_certificate, name="farmer_animal_certificate"),
    path("farmer/appointments/", admin_views.farmer_appointments, name="farmer_appointments"),
    path("farmer/profile/", admin_views.farmer_profile, name="farmer_profile"),
    path("api/registry/", include("registry.urls")),
    path("api/vet/", include("mock_vet_api.urls")),
    path("vet/", include("vetpages.urls")),
    path("", include("vaccination.urls")),
    path("", admin_views.public_home, name="home"),
]
