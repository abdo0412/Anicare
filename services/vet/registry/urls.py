from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import api

router = DefaultRouter()
router.register("clinics", api.ClinicViewSet, basename="clinic")
router.register("farmers", api.FarmerViewSet, basename="farmer")
router.register("animals", api.AnimalViewSet, basename="animal")
router.register("campaigns", api.CampaignViewSet, basename="campaign")
router.register("censuses", api.CensusViewSet, basename="census")
router.register("census-lines", api.CensusLineViewSet, basename="census-line")

urlpatterns = [
    path("", include(router.urls)),
    path("farmers/<int:pk>/link-account/", api.LinkInvitedFarmerAccountView.as_view(), name="farmer_link_account"),
    path("booklet/<int:farmer_id>/", api.FarmerBookletApiView.as_view(), name="farmer_booklet_api"),
    path("campaign-report-data/<int:pk>/", api.CampaignReportDataView.as_view(), name="campaign_report_data"),
    path("lookup/farmers/<int:pk>/", api.FarmerLookup.as_view(), name="farmer_lookup"),
    path("lookup/animals/<int:pk>/", api.AnimalLookup.as_view(), name="animal_lookup"),
    path("lookup/campaigns/<int:pk>/", api.CampaignLookup.as_view(), name="campaign_lookup"),
]
