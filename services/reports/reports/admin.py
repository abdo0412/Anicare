from django.contrib import admin

from .models import StoredReport


@admin.register(StoredReport)
class StoredReportAdmin(admin.ModelAdmin):
    list_display = ("id", "campaign_id", "campaign_name", "wilaya", "coverage_basis", "holders_count", "generated_by", "created_at")
    list_filter = ("coverage_basis", "wilaya")
    search_fields = ("campaign_name", "wilaya", "generated_by")
