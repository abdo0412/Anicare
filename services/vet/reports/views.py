from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render

import consul_client
from mock_vet_api.models import MockBatch, MockVaccination
from registry.models import CensusLine, Farmer
from registry.scope import animals_for, campaigns_for
from vaccination.models import Vaccination, VaccineBatch, VialReturn

from .calculations import SPECIES, campaign_balance, pad, species_results
from .pdf import render_pdf
from .sample_data import build_context


@login_required
def sample_report_view(request):
    context = build_context(coverage_basis=request.GET.get("basis", "target"))
    if request.GET.get("format") == "pdf":
        return render_pdf(request, "reports/campaign_report.html", context, filename="sample-campaign-report.pdf")
    return render(request, "reports/campaign_report.html", context)


@login_required
def campaign_fp6_report_view(request, pk):
    campaign = get_object_or_404(campaigns_for(request.user), pk=pk)
    basis = request.GET.get("basis", "presented")
    if basis not in ("target", "presented"):
        basis = "presented"
    fmt = request.GET.get("format", "html").lower()

    # If the standalone Report microservice (`services/reports`) is registered in Consul, proxy to it!
    found_reports = consul_client.discover("reports")
    if found_reports is not None:
        try:
            status_code, body = consul_client.call_service(
                "reports",
                f"campaigns/{campaign.pk}?basis={basis}&format={'pdf' if fmt == 'pdf' else 'html'}",
            )
            if status_code == 200:
                if fmt == "pdf":
                    resp = HttpResponse(body if isinstance(body, bytes) else str(body).encode("utf-8"), content_type="application/pdf")
                    resp["Content-Disposition"] = f'attachment; filename="report-campaign-{campaign.pk}.pdf"'
                    return resp
                return HttpResponse(body if isinstance(body, bytes) else str(body).encode("utf-8"))
        except consul_client.ServiceDiscoveryError:
            # Graceful degradation: the Reports service is registered but unreachable from
            # this node, so render the FP6 report locally from vet_db instead of failing.
            pass

    vaccs = list(MockVaccination.objects.filter(campaign_id=campaign.pk).select_related("batch"))
    ledger_vaccs = list(Vaccination.objects.filter(campaign__campaign_id=campaign.pk).select_related("batch"))
    animals = list(animals_for(request.user).select_related("farmer"))

    species_map = {
        "Bovin": "Cattle",
        "Cattle": "Cattle",
        "Ovin": "Sheep",
        "Sheep": "Sheep",
        "Caprin": "Goats",
        "Goats": "Goats",
        "Camelin": "Camels",
        "Camels": "Camels",
    }
    counts = {s: {"target": 0, "presented": 0, "vaccinated": 0} for s in SPECIES}

    census_lines = list(CensusLine.objects.filter(census__campaign_id=campaign.pk))
    for cl in census_lines:
        mapped = species_map.get(cl.species, "Poultry / other")
        counts[mapped]["target"] += cl.target_count
        counts[mapped]["presented"] += cl.presented_count

    animal_species_by_id = {}
    for a in animals:
        mapped = species_map.get(a.species, "Poultry / other")
        animal_species_by_id[a.id] = (a, mapped)
        if not census_lines:
            counts[mapped]["target"] += 1
            counts[mapped]["presented"] += 1

    holders_by_farmer = {}
    vaccinated_animals = set()
    for v in vaccs:
        if v.status == "completed" and v.animal_id not in vaccinated_animals:
            vaccinated_animals.add(v.animal_id)
            animal_obj, mapped = animal_species_by_id.get(v.animal_id, (None, "Poultry / other"))
            counts[mapped]["vaccinated"] += 1
            if counts[mapped]["vaccinated"] > counts[mapped]["presented"]:
                counts[mapped]["presented"] = counts[mapped]["vaccinated"]
            if counts[mapped]["presented"] > counts[mapped]["target"]:
                counts[mapped]["target"] = counts[mapped]["presented"]
            farmer_obj = animal_obj.farmer if animal_obj else Farmer.objects.filter(pk=v.farmer_id).first()
            if farmer_obj:
                h = holders_by_farmer.setdefault(
                    farmer_obj.id,
                    {
                        "farmer_id": farmer_obj.id,
                        "farmer_name": farmer_obj.full_name,
                        "wilaya": farmer_obj.wilaya,
                        "phone": farmer_obj.phone,
                        "presented_count": farmer_obj.animals.count() or 1,
                        "vaccinated_count": 0,
                        "doses_administered": 0,
                        "batch_numbers": v.batch.lot_number,
                    },
                )
                h["vaccinated_count"] += 1
                h["doses_administered"] += v.doses_administered

    for lv in ledger_vaccs:
        eff = 1 + sum(c.dose_delta for c in lv.corrections.all())
        if eff > 0:
            counts["Cattle"]["vaccinated"] += 1
            if counts["Cattle"]["vaccinated"] > counts["Cattle"]["presented"]:
                counts["Cattle"]["presented"] = counts["Cattle"]["vaccinated"]
            if counts["Cattle"]["presented"] > counts["Cattle"]["target"]:
                counts["Cattle"]["target"] = counts["Cattle"]["presented"]

    species_rows = [{"species": name, **counts[name]} for name in SPECIES]

    raw_batches = list(MockBatch.objects.filter(campaign_id=campaign.pk))
    batch_inputs = []
    for b in raw_batches:
        used = sum(v.doses_administered for v in vaccs if v.batch_id == b.id and v.status == "completed")
        vb = VaccineBatch.objects.filter(batch_number=b.lot_number).first()
        vr = VialReturn.objects.filter(batch=vb).first() if vb else None
        sealed_ret = vr.unused_vials if vr else 0
        empty_ret = vr.empty_vials if vr else 0
        broken_lost = (vr.broken_vials + vr.lost_vials) if vr else 0
        total_doses = b.balance_doses + used + (broken_lost * b.doses_per_vial)
        vials_rec = vb.vial_count if vb else max(1, (total_doses + b.doses_per_vial - 1) // b.doses_per_vial)
        batch_inputs.append({
            "vaccine": b.vaccine_name,
            "batch_no": b.lot_number,
            "expiry": b.expiration_date.strftime("%d/%m/%Y"),
            "vials_received": vials_rec,
            "doses_per_vial": b.doses_per_vial,
            "doses_used": used,
            "sealed_returned": sealed_ret,
            "empty_returned": empty_ret,
            "broken_lost": broken_lost,
            "counted_remaining": b.balance_doses,
        })

    balance = campaign_balance(batch_inputs)
    wilaya = campaign.clinic.wilaya if campaign.clinic else (campaign.location or "—")
    holders_list = pad(
        list(holders_by_farmer.values()),
        5,
        {
            "farmer_id": "",
            "farmer_name": "",
            "wilaya": "",
            "phone": "",
            "presented_count": "",
            "vaccinated_count": "",
            "doses_administered": "",
            "batch_numbers": "",
        },
    )
    context = {
        "template_notice": (
            "ANICAR project template - not an official government form. "
            "Working template: adapt and validate with the competent "
            "Algerian veterinary service before official use."
        ),
        "campaign": {
            "wilaya": wilaya,
            "daira_communes": campaign.location or "—",
            "reference_objective": f"CAMP-{campaign.pk} / {campaign.name}",
            "start_date": campaign.start_date.strftime("%d/%m/%Y"),
            "end_date": campaign.end_date.strftime("%d/%m/%Y"),
            "responsible": f"Dr. {request.user.get_full_name() or request.user.username}",
            "vaccines_used": ", ".join(b["vaccine"] for b in batch_inputs) or "—",
        },
        "species_rows": species_results(species_rows, basis=basis),
        "coverage_basis_text": "target population" if basis == "target" else "animals presented",
        "coverage_formula": (
            "vaccinated / target population x 100" if basis == "target" else "vaccinated / animals presented x 100"
        ),
        "balance": balance,
        "balance_explanation": "",
        "operations": {
            "farms_visited": f"{len(holders_by_farmer)} farmers reached",
            "sessions_teams": campaign.clinic.name if campaign.clinic else "—",
            "cold_chain": "Vaccines kept at 2-8 C in cool boxes with ice packs.",
        },
        "issues": pad([], 3, {"issue": "", "action": "", "responsible": ""}),
        "holders": holders_list,
        "conclusion": f"Campaign status: {campaign.get_status_display()}.",
        "annexes": {"annex1": True, "batch_record": True, "registers": True, "other": ""},
        "prepared_by": f"Dr. {request.user.get_full_name() or request.user.username}",
    }
    if fmt == "pdf":
        return render_pdf(request, "reports/campaign_report.html", context, filename=f"report-campaign-{campaign.pk}.pdf")
    return render(request, "reports/campaign_report.html", context)
