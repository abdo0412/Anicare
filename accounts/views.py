from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.views.generic import TemplateView

from .permissions import RoleRequiredMixin


@login_required
def home(request):
    """Send each user to the dashboard of their role."""
    user = request.user
    if user.is_vet:
        return redirect("vet_dashboard")
    if user.is_farmer:
        return redirect("farmer_dashboard")
    if user.is_staff:
        return redirect("admin:index")
    return redirect("no_role")


class VetDashboard(RoleRequiredMixin, TemplateView):
    allowed_roles = ["vet"]
    template_name = "accounts/vet_dashboard.html"


class FarmerDashboard(RoleRequiredMixin, TemplateView):
    allowed_roles = ["farmer"]
    template_name = "accounts/farmer_dashboard.html"


class NoRole(TemplateView):
    template_name = "accounts/no_role.html"
