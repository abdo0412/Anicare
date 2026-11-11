from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from mock_vet_api.models import MockBatch, MockVaccination
from registry.scope import animals_for, campaigns_for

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

    vaccs = list(MockVaccination.objects.filter(campaign_id=campaign.pk).select_related("batch"))
    animals = list(animals_for(request.user))

    species_map = {
        "Bovin": "Cattle",
        "Ovin": "Sheep",
        "Caprin": "Goats",
        "Camelin": "Camels",
    }
    counts = {s: {"target": 0, "presented": 0, "vaccinated": 0} for s in SPECIES}
    animal_species_by_id = {}
    for a in animals:
        mapped = species_map.get(a.species, "Poultry / other")
        animal_species_by_id[a.id] = mapped
        counts[mapped]["target"] += 1
        counts[mapped]["presented"] += 1

    vaccinated_animals = set()
    for v in vaccs:
        if v.status == "completed" and v.animal_id not in vaccinated_animals:
            vaccinated_animals.add(v.animal_id)
            mapped = animal_species_by_id.get(v.animal_id, "Poultry / other")
            counts[mapped]["vaccinated"] += 1
            if counts[mapped]["vaccinated"] > counts[mapped]["presented"]:
                counts[mapped]["presented"] = counts[mapped]["vaccinated"]
            if counts[mapped]["presented"] > counts[mapped]["target"]:
                counts[mapped]["target"] = counts[mapped]["presented"]

    species_rows = [{"species": name, **counts[name]} for name in SPECIES]

    raw_batches = list(MockBatch.objects.filter(campaign_id=campaign.pk))
    batch_inputs = []
    for b in raw_batches:
        used = sum(v.doses_administered for v in vaccs if v.batch_id == b.id and v.status == "completed")
        total_doses = b.balance_doses + used
        vials_rec = max(1, (total_doses + b.doses_per_vial - 1) // b.doses_per_vial)
        batch_inputs.append({
            "vaccine": b.vaccine_name,
            "batch_no": b.lot_number,
            "expiry": b.expiration_date.strftime("%d/%m/%Y"),
            "vials_received": vials_rec,
            "doses_per_vial": b.doses_per_vial,
            "doses_used": used,
            "sealed_returned": 0,
            "empty_returned": 0,
            "broken_lost": 0,
            "counted_remaining": b.balance_doses,
        })

    balance = campaign_balance(batch_inputs)
    wilaya = campaign.clinic.wilaya if campaign.clinic else (campaign.location or "—")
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
            "farms_visited": f"{len({v.farmer_id for v in vaccs})} farmers reached",
            "sessions_teams": campaign.clinic.name if campaign.clinic else "—",
            "cold_chain": "Vaccines kept at 2-8 C in cool boxes with ice packs.",
        },
        "issues": pad([], 3, {"issue": "", "action": "", "responsible": ""}),
        "conclusion": f"Campaign status: {campaign.get_status_display()}.",
        "annexes": {"annex1": True, "batch_record": True, "registers": True, "other": ""},
        "prepared_by": f"Dr. {request.user.get_full_name() or request.user.username}",
    }
    if request.GET.get("format") == "pdf":
        return render_pdf(request, "reports/campaign_report.html", context, filename=f"report-campaign-{campaign.pk}.pdf")
    return render(request, "reports/campaign_report.html", context)
