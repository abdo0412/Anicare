import socket

from django.conf import settings
from django.http import JsonResponse
from django.urls import path


def health(request):
    # Consul calls this every 10 seconds. Keep it fast and simple.
    return JsonResponse({"status": "ok", "service": settings.SERVICE_NAME})


def whoami(request):
    return JsonResponse({"service": settings.SERVICE_NAME, "container": socket.gethostname()})


urlpatterns = [
    path("health", health),
    path("whoami", whoami),
]
