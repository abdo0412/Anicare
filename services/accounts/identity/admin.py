from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import AccountProfile

User = get_user_model()


@admin.action(description="Approve selected accounts (set status to active)")
def approve_accounts(modeladmin, request, queryset):
    for profile in queryset.select_related("user"):
        profile.status = AccountProfile.Status.ACTIVE
        profile.rejection_reason = ""
        profile.save()


@admin.action(description="Suspend / Reject selected accounts (set status to suspended)")
def suspend_accounts(modeladmin, request, queryset):
    for profile in queryset.select_related("user"):
        profile.status = AccountProfile.Status.SUSPENDED
        profile.save()


@admin.action(description="Set selected accounts to pending")
def mark_pending(modeladmin, request, queryset):
    for profile in queryset.select_related("user"):
        profile.status = AccountProfile.Status.PENDING
        profile.save()


@admin.action(description="Set selected accounts to invited")
def mark_invited(modeladmin, request, queryset):
    for profile in queryset.select_related("user"):
        profile.status = AccountProfile.Status.INVITED
        profile.save()


@admin.register(AccountProfile)
class AccountProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "full_name", "role", "status", "clinic_id", "wilaya", "phone", "created_at")
    list_filter = ("role", "status", "wilaya", "clinic_id")
    search_fields = ("user__username", "user__email", "full_name", "phone", "license_number")
    actions = [approve_accounts, suspend_accounts, mark_pending, mark_invited]


class AccountProfileInline(admin.StackedInline):
    model = AccountProfile
    can_delete = False
    verbose_name_plural = "Account Profile (Role, Status & Clinic)"


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = (AccountProfileInline,)
