from django.urls import path

from . import views

app_name = "batches"

urlpatterns = [
    path("", views.BatchListView.as_view(), name="list"),
    path("new/", views.BatchCreateView.as_view(), name="create"),
    path("<int:pk>/", views.BatchDetailView.as_view(), name="detail"),
    path("<int:pk>/return/", views.ReturnCreateView.as_view(), name="return"),
]