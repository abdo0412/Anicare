import uuid
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

import amqp_client
from mock_vet_api.models import MockStockOp, MockVaccination
from registry.models import Campaign, VetAppointment
from registry.permissions import is_admin, is_farmer, is_vet_or_admin, vet_clinic
from registry.scope import animals_for, campaigns_for, can_edit_campaign, farmers_for

from . import forms, ops, reports
from .vetapi import VetAPIError, VetAPIUnavailable, get_client


def vet_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not is_vet_or_admin(request.user):
            if is_farmer(request.user):
                return redirect("farmer_booklet")
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return login_required(wrapper)


def paginate(request, qs, per=15):
    params = request.GET.copy()
    params.pop("page", None)
    page = Paginator(qs, per).get_page(request.GET.get("page"))
    return page, params.urlencode()


# =============================== farmers ===============================
@vet_required
def farmer_list(request):
    qs = farmers_for(request.user).annotate(animal_count=Count("animals"))
    q, wilaya, active = request.GET.get("q", "").strip(), request.GET.get("wilaya", ""), request.GET.get("active", "")
    if q:
        qs = qs.filter(full_name__icontains=q) | qs.filter(phone__icontains=q) | qs.filter(email__icontains=q)
    if wilaya:
        qs = qs.filter(wilaya=wilaya)
    if active in ("0", "1"):
        qs = qs.filter(is_active=active == "1")
    sorts = {"name": "full_name", "-name": "-full_name", "recent": "-registered_at", "animals": "-animal_count"}
    sort = request.GET.get("sort", "name")
    qs = qs.order_by(sorts.get(sort, "full_name"))
    page, qstring = paginate(request, qs)
    wilayas = farmers_for(request.user).order_by("wilaya").values_list("wilaya", flat=True).distinct()
    return render(request, "vetpages/farmer_list.html", {
        "page": page, "qstring": qstring, "q": q, "wilaya": wilaya, "active": active, "sort": sort, "wilayas": wilayas})


@vet_required
def farmer_detail(request, pk):
    farmer = get_object_or_404(farmers_for(request.user), pk=pk)
    return render(request, "vetpages/farmer_detail.html", {"farmer": farmer, "animals": farmer.animals.all()})


@vet_required
@require_http_methods(["GET", "POST"])
def farmer_form(request, pk=None):
    farmer = get_object_or_404(farmers_for(request.user), pk=pk) if pk else None
    form = forms.FarmerForm(request.POST or None, instance=farmer, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if not is_admin(request.user):
            obj.clinic = vet_clinic(request.user)
        obj.save()
        messages.success(request, _("Agriculteur enregistré."))
        return redirect("farmer_detail", pk=obj.pk)
    return render(request, "vetpages/form.html", {"form": form, "title": _("Modifier l'agriculteur") if farmer else _("Nouvel agriculteur"),
                                                  "back": "farmer_list"})


@vet_required
@require_http_methods(["GET", "POST"])
def animal_create(request, farmer_pk):
    farmer = get_object_or_404(farmers_for(request.user), pk=farmer_pk)
    form = forms.AnimalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        animal = form.save(commit=False)
        animal.farmer = farmer
        if farmer.animals.filter(tag_number=animal.tag_number).exists():
            form.add_error("tag_number", _("Ce numéro existe déjà pour cet agriculteur."))
        else:
            animal.save()
            messages.success(request, _("Animal ajouté."))
            return redirect("farmer_detail", pk=farmer.pk)
    return render(request, "vetpages/form.html", {"form": form, "title": _("Nouvel animal"), "back": "farmer_list"})


# =============================== campaigns ===============================
@vet_required
def campaign_list(request):
    qs = campaigns_for(request.user)
    p = request.GET
    if p.get("status"):
        qs = qs.filter(status=p["status"])
    if p.get("date_from"):
        qs = qs.filter(end_date__gte=p["date_from"])
    if p.get("date_to"):
        qs = qs.filter(start_date__lte=p["date_to"])
    if p.get("q"):
        qs = qs.filter(name__icontains=p["q"])
    page, qstring = paginate(request, qs)
    for c in page:
        c.can_edit = can_edit_campaign(request.user, c)
    return render(request, "vetpages/campaign_list.html", {"page": page, "qstring": qstring, "statuses": Campaign.Status.choices})


@vet_required
def campaign_detail(request, pk):
    campaign = get_object_or_404(campaigns_for(request.user), pk=pk)
    stats, unavailable = None, False
    try:
        stats = reports.summarize(reports.scoped_vaccinations(request.user, campaign_id=campaign.pk))
    except VetAPIUnavailable:
        unavailable = True
    return render(request, "vetpages/campaign_detail.html", {
        "campaign": campaign, "stats": stats, "unavailable": unavailable, "can_edit": can_edit_campaign(request.user, campaign)})


@vet_required
@require_http_methods(["GET", "POST"])
def campaign_form(request, pk=None):
    campaign = get_object_or_404(campaigns_for(request.user), pk=pk) if pk else None
    if campaign and not can_edit_campaign(request.user, campaign):
        raise PermissionDenied
    form = forms.CampaignForm(request.POST or None, instance=campaign, user=request.user)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if not is_admin(request.user):
            obj.clinic = vet_clinic(request.user)
        obj.save()
        messages.success(request, _("Campagne enregistrée."))
        return redirect("campaign_detail", pk=obj.pk)
    return render(request, "vetpages/form.html", {"form": form, "title": _("Modifier la campagne") if campaign else _("Nouvelle campagne"),
                                                  "back": "campaign_list"})


# =============================== vaccination form ===============================
def _batch_choices(batches):
    return [(str(b["id"]), f'{b["vaccine_name"]} — {b["lot_number"]} ({b["balance_doses"]} doses, exp. {b["expiration_date"]})')
            for b in batches if b["status"] != "expired" and b["balance_doses"] > 0]


def api_error_text(exc):
    if exc.code == "insufficient_stock":
        return _("Stock insuffisant dans ce lot (solde actuel : %(n)s doses).") % {"n": exc.payload.get("balance_doses", "?")}
    return _("Le service de stock a refusé l'opération.")


def _push_field_errors(form, exc, mapping):
    placed = False
    for api_field, messages_ in exc.field_errors.items():
        target = mapping.get(api_field)
        if target and target in form.fields:
            form.add_error(target, _("Refusé par le service de stock : %(m)s") % {"m": ", ".join(map(str, messages_))})
            placed = True
    if not placed:
        form.add_error(None, api_error_text(exc))


@vet_required
@require_http_methods(["GET", "POST"])
def vaccination_create(request):
    client, unavailable, choices = get_client(), False, []
    try:
        choices = _batch_choices(client.list_batches())
    except VetAPIUnavailable:
        unavailable = True
    kwargs = {"user": request.user, "batch_choices": choices}
    if request.method == "GET":
        initial = {k: request.GET[k] for k in ("farmer", "animal", "campaign") if request.GET.get(k, "").isdigit()}
        form = forms.VaccinationForm(initial=initial, **kwargs)
        return render(
            request,
            "vetpages/vaccination_form.html",
            {"form": form, "unavailable": unavailable, "appointment_id": request.GET.get("appointment", "")},
        )

    form = forms.VaccinationForm(request.POST, **kwargs)
    if unavailable:
        messages.error(request, _("Le service de stock est indisponible. Réessayez plus tard."))
    elif form.is_valid():
        cd = form.cleaned_data
        payload = {
            "farmer_id": cd["farmer"].pk, "animal_id": cd["animal"].pk,
            "campaign_id": cd["campaign"].pk if cd["campaign"] else None, "batch_id": int(cd["batch"]),
            "vaccination_date": cd["vaccination_date"].isoformat(), "doses_administered": cd["doses"],
            "next_due_date": cd["next_due_date"].isoformat() if cd["next_due_date"] else None,
            "notes": cd["notes"],
            "veterinarian_id": request.user.pk,  # taken from the session, never from the form
        }
        key = str(cd["submission_id"])
        state, result = ops.execute(request.user, "vaccination", cd["submission_id"],
                                    f'farmer {payload["farmer_id"]} animal {payload["animal_id"]} batch {payload["batch_id"]}',
                                    lambda: client.create_vaccination(payload, key))
        if state in ("ok", "already"):
            appt_id = request.POST.get("appointment_id") or request.GET.get("appointment")
            appt_qs = VetAppointment.objects.filter(farmer=cd["farmer"], status__in=["pending", "scheduled"])
            if appt_id and str(appt_id).isdigit():
                appt_qs = appt_qs.filter(pk=int(appt_id))
            else:
                appt_qs = appt_qs.filter(animal=cd["animal"])
            for appt in appt_qs:
                appt.status = VetAppointment.Status.COMPLETED
                appt.farmer_notified = True
                if not appt.vet_notes:
                    appt.vet_notes = _("Vaccination effectuée et carnet mis à jour.")
                appt.save(update_fields=["status", "farmer_notified", "vet_notes"])

            if state == "ok":
                amqp_client.publish_event(
                    "vaccination.recorded",
                    {
                        "farmer_id": payload["farmer_id"],
                        "animal_id": payload["animal_id"],
                        "batch_id": payload["batch_id"],
                        "doses": payload["doses_administered"],
                        "balance_after": result.get("batch_balance_after") if isinstance(result, dict) else None,
                    },
                )
            messages.success(request, _("Vaccination enregistrée.") if state == "ok" else _("Cette vaccination était déjà enregistrée."))
            if state == "ok" and "batch_balance_after" in result:
                messages.info(request, _("Solde du lot après l'opération : %(n)s doses.") % {"n": result["batch_balance_after"]})
            return redirect("farmer_detail", pk=cd["farmer"].pk)
        if state == "in_progress":
            messages.warning(request, _("Cette demande est déjà en cours de traitement."))
        elif state == "failed":
            _push_field_errors(form, result, {"batch_id": "batch", "doses_administered": "doses", "vaccination_date": "vaccination_date",
                                              "next_due_date": "next_due_date", "animal_id": "animal", "farmer_id": "farmer"})
            data = request.POST.copy()
            data["submission_id"] = str(uuid.uuid4())  # a refused request gets a fresh key
            form.data = data
        else:  # unknown outcome: keep the SAME key so a retry cannot create a second vaccination
            messages.error(request, _("Le service de stock ne répond pas : l'opération est peut-être enregistrée. Vérifiez avant de renvoyer."))
    return render(request, "vetpages/vaccination_form.html", {"form": form, "unavailable": unavailable}, status=200)


@vet_required
def vaccination_animals(request):
    farmer_id = request.GET.get("farmer", "")
    animals = animals_for(request.user).filter(farmer_id=farmer_id) if farmer_id.isdigit() else animals_for(request.user).none()
    return render(request, "vetpages/_animal_options.html", {"animals": animals})


# =============================== batches ===============================
@vet_required
def batch_list(request):
    p = request.GET
    batches, unavailable = [], False
    try:
        batches = get_client().list_batches(q=p.get("q", "").strip(), status=p.get("status", ""), campaign_id=p.get("campaign", ""))
    except VetAPIUnavailable:
        unavailable = True
    names = Campaign.objects.in_bulk({b["campaign_id"] for b in batches if b.get("campaign_id")})
    for b in batches:
        b["campaign_name"] = names[b["campaign_id"]].name if b.get("campaign_id") in names else ""
    alerts = {
        "low": sum(b["status"] == "low" for b in batches),
        "expired": sum(b["status"] == "expired" for b in batches),
        "expiring_soon": sum(bool(b.get("expiring_soon")) for b in batches),
    }
    return render(request, "vetpages/batch_list.html", {
        "batches": batches, "unavailable": unavailable, "alerts": alerts, "campaigns": campaigns_for(request.user)})


@vet_required
@require_http_methods(["GET", "POST"])
def batch_detail(request, batch_id):
    client = get_client()
    try:
        batch = client.get_batch(batch_id)
    except VetAPIError as exc:
        if exc.status == 404:
            raise Http404
        raise
    except VetAPIUnavailable:
        return render(request, "vetpages/batch_detail.html", {"unavailable": True, "batch_id": batch_id})
    return_form, correction_form = forms.VialReturnForm(prefix="r"), forms.CorrectionForm(prefix="c")
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "return":
            return_form = forms.VialReturnForm(request.POST, prefix="r")
            form, kind = return_form, "return"
            call = lambda cd, key: client.return_vials(batch_id, cd["vials"], cd["reason"], key)
            mapping = {"vials": "vials", "reason": "reason"}
        elif action == "correction":
            correction_form = forms.CorrectionForm(request.POST, prefix="c")
            form, kind = correction_form, "correction"
            call = lambda cd, key: client.correct_stock(batch_id, cd["delta_doses"], cd["reason"], key)
            mapping = {"delta_doses": "delta_doses", "reason": "reason"}
        else:
            raise PermissionDenied
        if form.is_valid():
            cd, key = form.cleaned_data, str(form.cleaned_data["submission_id"])
            state, result = ops.execute(request.user, kind, cd["submission_id"], f"batch {batch_id} {kind}", lambda: call(cd, key))
            if state in ("ok", "already"):
                messages.success(request, _("Opération enregistrée dans le registre de stock."))
                return redirect("batch_detail", batch_id=batch_id)
            if state == "in_progress":
                messages.warning(request, _("Cette demande est déjà en cours de traitement."))
            elif state == "failed":
                _push_field_errors(form, result, mapping)
            else:
                messages.error(request, _("Le service de stock ne répond pas : l'opération est peut-être enregistrée. Vérifiez avant de renvoyer."))
    doses_used = sum(
        v.doses_administered
        for v in MockVaccination.objects.filter(batch_id=batch_id, status="completed")
    )
    stock_ops = list(MockStockOp.objects.filter(batch_id=batch_id).order_by("-created_at")[:10])
    returned_doses = sum(op.delta_doses for op in stock_ops if op.kind == "return")
    correction_doses = sum(op.delta_doses for op in stock_ops if op.kind == "correction")
    dpv = max(1, batch.get("doses_per_vial", 10))
    reconciliation = {
        "doses_used": doses_used,
        "returned_vials": returned_doses // dpv,
        "returned_doses": returned_doses,
        "correction_doses": correction_doses,
        "estimated_vials_remaining": (batch.get("balance_doses", 0) + dpv - 1) // dpv,
    }
    return render(
        request,
        "vetpages/batch_detail.html",
        {
            "batch": batch,
            "return_form": return_form,
            "correction_form": correction_form,
            "reconciliation": reconciliation,
            "stock_ops": stock_ops,
        },
    )


# =============================== reports ===============================
@vet_required
def report_index(request):
    form = forms.ReportForm(request.GET or None, user=request.user)
    rows, stats, unavailable = [], None, False
    if request.GET and form.is_valid():
        cd = form.cleaned_data
        filters = {"campaign_id": cd["campaign"].pk if cd["campaign"] else "", "farmer_id": cd["farmer"].pk if cd["farmer"] else "",
                   "date_from": cd["date_from"].isoformat() if cd["date_from"] else "",
                   "date_to": cd["date_to"].isoformat() if cd["date_to"] else "", "status": cd["status"]}
        try:
            rows = reports.scoped_vaccinations(request.user, **filters)
        except VetAPIUnavailable:
            unavailable = True
        else:
            if "download" in request.GET:
                return reports.csv_response(rows, filters["date_from"], filters["date_to"])
            stats = reports.summarize(rows)
    params = request.GET.copy()
    params.pop("download", None)
    return render(request, "vetpages/report.html", {"form": form, "rows": rows[:200], "stats": stats, "unavailable": unavailable,
                                                    "searched": bool(request.GET) and form.is_valid(), "qstring": params.urlencode()})


# =============================== vet appointments ===============================
@vet_required
@require_http_methods(["GET", "POST"])
def vet_appointments(request):
    """Veterinarian Appointment Queue: review, schedule, or complete Farmer visit requests."""
    clinic = vet_clinic(request.user)
    qs = VetAppointment.objects.select_related("farmer", "clinic", "animal", "campaign")
    if not is_admin(request.user) and clinic:
        qs = qs.filter(clinic=clinic)

    if request.method == "POST":
        appt = get_object_or_404(qs, pk=request.POST.get("appointment_id"))
        action = request.POST.get("action")
        vet_notes = (request.POST.get("vet_notes") or "").strip()
        scheduled_date = (request.POST.get("scheduled_date") or "").strip() or appt.preferred_date

        if action == "schedule":
            appt.status = VetAppointment.Status.SCHEDULED
            appt.scheduled_date = scheduled_date
            appt.vet_notes = vet_notes or _("Rendez-vous confirmé par le vétérinaire.")
            appt.farmer_notified = True
            appt.save()
            messages.success(request, _("Rendez-vous confirmé et notification envoyée à l'agriculteur."))
        elif action == "complete":
            appt.status = VetAppointment.Status.COMPLETED
            if vet_notes:
                appt.vet_notes = vet_notes
            appt.farmer_notified = True
            appt.save()
            messages.success(request, _("Visite marquée comme terminée."))
        elif action == "cancel":
            appt.status = VetAppointment.Status.CANCELLED
            if vet_notes:
                appt.vet_notes = vet_notes
            appt.farmer_notified = True
            appt.save()
            messages.warning(request, _("Rendez-vous annulé."))
        if action in ("schedule", "complete", "cancel"):
            amqp_client.publish_event(
                f"appointment.{appt.status}",
                {
                    "appointment_id": appt.pk,
                    "farmer": appt.farmer.full_name,
                    "scheduled_date": str(appt.scheduled_date or appt.preferred_date or ""),
                },
            )
        return redirect("vet_appointments")

    status_filter = request.GET.get("status", "")
    if status_filter:
        qs = qs.filter(status=status_filter)

    counts = {
        "pending": VetAppointment.objects.filter(**({"clinic": clinic} if (not is_admin(request.user) and clinic) else {}), status="pending").count(),
        "scheduled": VetAppointment.objects.filter(**({"clinic": clinic} if (not is_admin(request.user) and clinic) else {}), status="scheduled").count(),
        "completed": VetAppointment.objects.filter(**({"clinic": clinic} if (not is_admin(request.user) and clinic) else {}), status="completed").count(),
    }
    return render(
        request,
        "vetpages/appointments.html",
        {
            "appointments": qs,
            "counts": counts,
            "status_filter": status_filter,
            "statuses": VetAppointment.Status.choices,
        },
    )
