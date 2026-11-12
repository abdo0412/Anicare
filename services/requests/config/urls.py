import socket

from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.views import serve as staticfiles_serve
from django.http import JsonResponse
from django.urls import path, re_path

from cases import views as case_views


def health(request):
    return JsonResponse({"status": "ok", "service": settings.SERVICE_NAME})


def whoami(request):
    return JsonResponse({"service": settings.SERVICE_NAME, "container": socket.gethostname()})


urlpatterns = [
    re_path(r"^static/(?P<path>.*)$", staticfiles_serve, {"insecure": True}),
    path("health", health),
    path("whoami", whoami),
    path("admin/", admin.site.urls),
    path("cases", case_views.cases_view),
    path("cases/", case_views.cases_view),
    path("cases/<int:case_id>", case_views.case_detail_view),
    path("cases/<int:case_id>/", case_views.case_detail_view),
    path("cases/<int:case_id>/updates", case_views.case_updates_view),
    path("cases/<int:case_id>/updates/", case_views.case_updates_view),
]
