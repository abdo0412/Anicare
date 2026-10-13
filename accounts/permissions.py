from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Use on every view that is limited to a role.

    Anonymous users are sent to the login page; logged-in users with the wrong
    role get a 403. Set `allowed_roles` on the view, e.g. ["vet"].
    """

    allowed_roles: list[str] = []

    def test_func(self):
        return self.request.user.role in self.allowed_roles

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            from django.core.exceptions import PermissionDenied

            raise PermissionDenied
        return super().handle_no_permission()
