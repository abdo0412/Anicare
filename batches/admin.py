from django.contrib import admin

from .models import VaccineBatch, VialReturn

admin.site.register(VaccineBatch)
admin.site.register(VialReturn)