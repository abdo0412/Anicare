from django.urls import path

from reports import views as report_views
from . import views

urlpatterns = [
    path("home/", views.vet_home, name="vet_home"),
    path("farmers/", views.farmer_list, name="farmer_list"),
    path("farmers/new/", views.farmer_form, name="farmer_create"),
    path("farmers/<int:pk>/", views.farmer_detail, name="farmer_detail"),
    path("farmers/<int:pk>/edit/", views.farmer_form, name="farmer_edit"),
    path("farmers/<int:pk>/batch-vaccinate/", views.farmer_batch_vaccinate, name="farmer_batch_vaccinate"),
    path("farmers/<int:pk>/invite-account/", views.farmer_invite_account, name="farmer_invite_account"),
    path("farmers/<int:pk>/link-account/", views.farmer_link_account, name="farmer_link_account"),
    path("farmers/<int:farmer_pk>/animals/new/", views.animal_create, name="animal_create"),
    path("farmers/<int:farmer_pk>/censuses/new/", views.census_create, name="census_create"),
    path("appointments/", views.vet_appointments, name="vet_appointments"),
    path("campaigns/", views.campaign_list, name="campaign_list"),
    path("campaigns/new/", views.campaign_form, name="campaign_create"),
    path("campaigns/<int:pk>/", views.campaign_detail, name="campaign_detail"),
    path("campaigns/<int:pk>/edit/", views.campaign_form, name="campaign_edit"),
    path("campaigns/<int:pk>/stock/", views.campaign_stock_action, name="campaign_stock_action"),
    path("campaigns/<int:pk>/fp6/", report_views.campaign_fp6_report_view, name="campaign_fp6_report"),
    path("vaccinations/new/", views.vaccination_create, name="vaccination_create"),
    path("vaccinations/animals/", views.vaccination_animals, name="vaccination_animals"),
    path("batches/", views.batch_list, name="batch_list"),
    path("batches/<int:batch_id>/", views.batch_detail, name="batch_detail"),
    path("reports/", views.report_index, name="report_index"),
    path("reports/sample/", report_views.sample_report_view, name="sample_fp6_report"),
]
