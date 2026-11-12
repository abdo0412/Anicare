from django.contrib import admin

from .models import Case, CaseUpdate


class CaseUpdateInline(admin.TabularInline):
    model = CaseUpdate
    extra = 0


@admin.register(Case)
class CaseAdmin(admin.ModelAdmin):
    list_display = ("id", "subject", "farmer_id", "farmer_name", "clinic_id", "request_type", "status", "created_at")
    list_filter = ("status", "request_type", "clinic_id")
    search_fields = ("subject", "farmer_name", "animal_tag", "description")
    inlines = [CaseUpdateInline]


@admin.register(CaseUpdate)
class CaseUpdateAdmin(admin.ModelAdmin):
    list_display = ("id", "case", "author_role", "author_name", "new_status", "created_at")
    list_filter = ("author_role", "new_status")
