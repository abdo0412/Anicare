import csv
from datetime import datetime

from django.http import HttpResponse
from django.utils.translation import gettext as _

from registry.models import Animal, Campaign, Farmer
from registry.permissions import is_admin
from registry.scope import farmers_for

from .vetapi import get_client


def scoped_vaccinations(user, **filters):
    """Vaccination rows from the Vet API (authoritative), limited to farmers this user may see,
    enriched with names from the registry. Raises VetAPIUnavailable if the API is down."""
    rows = get_client().list_vaccinations(**filters)
    if not is_admin(user):
        allowed = set(farmers_for(user).values_list("id", flat=True))
        rows = [r for r in rows if r["farmer_id"] in allowed]
    farmers = Farmer.objects.in_bulk({r["farmer_id"] for r in rows})
    animals = Animal.objects.in_bulk({r["animal_id"] for r in rows})
    campaigns = Campaign.objects.in_bulk({r["campaign_id"] for r in rows if r.get("campaign_id")})
    out = []
    for r in rows:
        f, a, c = farmers.get(r["farmer_id"]), animals.get(r["animal_id"]), campaigns.get(r.get("campaign_id"))
        out.append({**r, "farmer_name": f.full_name if f else "", "animal_tag": a.tag_number if a else "",
                    "species": a.species if a else "", "campaign_name": c.name if c else ""})
    return out


def summarize(rows):
    return {"count": len(rows), "doses": sum(r["doses_administered"] for r in rows)}


def _safe(value):
    """Neutralise spreadsheet formula injection (=, +, -, @)."""
    value = "" if value is None else value
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


COLUMNS = [("id", "Réf."), ("vaccination_date", "Date"), ("farmer_id", "ID agriculteur"), ("farmer_name", "Agriculteur"),
           ("animal_id", "ID animal"), ("animal_tag", "N° animal"), ("species", "Espèce"), ("campaign_id", "ID campagne"),
           ("campaign_name", "Campagne"), ("vaccine_name", "Vaccin"), ("lot_number", "Lot"),
           ("doses_administered", "Doses"), ("next_due_date", "Prochaine vaccination"), ("status", "Statut")]


def csv_response(rows, date_from=None, date_to=None):
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    name = f"vaccinations_{date_from or 'debut'}_{date_to or 'fin'}_{stamp}.csv"
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    response.write("\ufeff")  # BOM so Excel reads Arabic/accents correctly
    writer = csv.writer(response)
    writer.writerow([_(label) for _key, label in COLUMNS])
    for r in rows:
        writer.writerow([_safe(r.get(key)) for key, _label in COLUMNS])
    return response
