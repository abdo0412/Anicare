from django.contrib import admin
from .models import Animal, Campaign, Clinic, Farmer, VetProfile

for m in (Clinic, VetProfile, Farmer, Animal, Campaign):
    admin.site.register(m)
