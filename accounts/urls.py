from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("vet/", views.VetDashboard.as_view(), name="vet_dashboard"),
    path("farmer/", views.FarmerDashboard.as_view(), name="farmer_dashboard"),
    path("no-role/", views.NoRole.as_view(), name="no_role"),
]
