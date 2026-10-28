from django.urls import path

from . import views

urlpatterns = [
    path("campaigns", views.campaigns),
    path("campaigns/<int:campaign_id>", views.campaign_detail),
    path("campaigns/<int:campaign_id>/close", views.close_campaign_view),
    path("batches", views.batches),
    path("batches/<int:batch_id>", views.batch_detail),
    path("vaccinations", views.vaccinations),
    path("vaccinations/<int:vaccination_id>/corrections", views.vaccination_corrections),
]
