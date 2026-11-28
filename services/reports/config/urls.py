import socket

from django.conf import settings
from django.contrib import admin
from django.contrib.staticfiles.views import serve as staticfiles_serve
from django.http import JsonResponse
from django.urls import path, re_path

from reports import views as report_views


def health(request):
    return JsonResponse({"status": "ok", "service": settings.SERVICE_NAME})


def whoami(request):
    return JsonResponse({"service": settings.SERVICE_NAME, "container": socket.gethostname()})


urlpatterns = [
    re_path(r"^static/(?P<path>.*)$", staticfiles_serve, {"insecure": True}),
    path("health", health),
    path("whoami", whoami),
    path("admin/", admin.site.urls),
    path("sample", report_views.sample_report_view),
    path("sample/", report_views.sample_report_view),
    path("campaigns/<int:campaign_id>", report_views.campaign_report_view),
    path("campaigns/<int:campaign_id>/", report_views.campaign_report_view),
    path("async/campaigns/<int:campaign_id>", report_views.enqueue_async_report_view),
    path("async/campaigns/<int:campaign_id>/", report_views.enqueue_async_report_view),
    path("stored", report_views.stored_reports_list_view),

    path("stored/", report_views.stored_reports_list_view),
    path("stored/<int:report_id>", report_views.stored_report_detail_view),
    path("stored/<int:report_id>/", report_views.stored_report_detail_view),
]
