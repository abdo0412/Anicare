import socket

from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.views import serve as staticfiles_serve
from django.http import JsonResponse
from django.urls import path, re_path

from identity import views as identity_views


def health(request):
    return JsonResponse({"status": "ok", "service": settings.SERVICE_NAME})


def whoami(request):
    return JsonResponse({"service": settings.SERVICE_NAME, "container": socket.gethostname()})


urlpatterns = [
    re_path(r"^static/(?P<path>.*)$", staticfiles_serve, {"insecure": True}),
    path("health", health),
    path("whoami", whoami),
    path("admin/", admin.site.urls),
    path("register", identity_views.register_view),
    path("invite", identity_views.invite_farmer_view),
    path("login", identity_views.login_view),
    path("verify", identity_views.verify_view),
    path("accounts", identity_views.accounts_list_view),
    path("accounts/<int:user_id>", identity_views.account_detail_view),
    path("accounts/<int:user_id>/status", identity_views.status_update_view),
]
