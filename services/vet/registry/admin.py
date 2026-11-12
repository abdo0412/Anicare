from django.contrib import admin

from .models import Animal, Campaign, Census, CensusLine, Clinic, Farmer, RegistrationRequest, VetAppointment, VetProfile


class CensusLineInline(admin.TabularInline):
    model = CensusLine
    extra = 1


@admin.register(Census)
class CensusAdmin(admin.ModelAdmin):
    list_display = ("id", "farmer", "campaign", "census_date", "created_at")
    list_filter = ("census_date", "campaign")
    inlines = [CensusLineInline]


for m in (Clinic, VetProfile, Farmer, Animal, Campaign, CensusLine, RegistrationRequest, VetAppointment):
    admin.site.register(m)
