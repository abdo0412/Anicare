import os
import socket

from django.conf import settings
from django.http import JsonResponse
from django.urls import path

from identity import views as identity_views


def health(request):
    # Consul calls this every 10 seconds. Keep it fast and simple.
    return JsonResponse({"status": "ok", "service": settings.SERVICE_NAME})


def whoami(request):
    return JsonResponse(
        {
            "service": settings.SERVICE_NAME,
            "container": socket.gethostname(),
            "node": os.environ.get("NODE_NAME") or socket.gethostname(),
            "address": os.environ.get("SERVICE_ADDRESS", ""),
        }
    )


urlpatterns = [
    path("health", health),
    path("whoami", whoami),
    path("register", identity_views.register_view),
    path("login", identity_views.login_view),
    path("verify", identity_views.verify_view),
    path("accounts", identity_views.accounts_list_view),
    path("accounts/<int:user_id>/status", identity_views.status_update_view),
]
