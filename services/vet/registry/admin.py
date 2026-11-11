from django.contrib import admin
from .models import Animal, Campaign, Clinic, Farmer, RegistrationRequest, VetProfile

for m in (Clinic, VetProfile, Farmer, Animal, Campaign, RegistrationRequest):
    admin.site.register(m)
