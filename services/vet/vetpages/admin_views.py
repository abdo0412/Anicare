import base64
import csv
import json
import urllib.request
import uuid
from datetime import date, timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import connection
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

import amqp_client
import consul_client
from mock_vet_api.models import MockBatch, MockVaccination

from registry.accounts_auth import issue_local_accounts_token, verify_accounts_token
from registry.models import Animal, Campaign, Census, CensusLine, Clinic, Farmer, RegistrationRequest, VetAppointment, VetProfile
from registry.permissions import farmer_for_user, is_admin, is_farmer, is_vet_or_admin
from reports.pdf import render_pdf
from vetpages.models import OperationLog

User = get_user_model()


def admin_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not is_admin(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return login_required(wrapper)


@login_required
def post_login(request):
    """Route user to the appropriate workspace according to their role (UML Section 1)."""
    if is_admin(request.user):
        return redirect("admin_dashboard")
    if is_vet_or_admin(request.user):
        return redirect("vet_home")
    if is_farmer(request.user):
        return redirect("farmer_home")
    return redirect("login")


def public_home(request):
    """Public landing page before signing in, showcasing Anicar for Farmers, Vets, and Clinics."""
    stats = {
        "farmers": Farmer.objects.count(),
        "animals": Animal.objects.count(),
        "clinics": Clinic.objects.count(),
        "campaigns": Campaign.objects.filter(status__in=["active", "planned"]).count(),
        "vaccinations": MockVaccination.objects.count(),
    }
    active_campaigns = Campaign.objects.select_related("clinic").filter(status__in=["active", "planned"])[:4]
    clinics = Clinic.objects.annotate(vet_count=Count("vets", distinct=True))[:6]
    return render(
        request,
        "public/home.html",
        {
            "stats": stats,
            "active_campaigns": active_campaigns,
            "clinics": clinics,
        },
    )


@require_http_methods(["GET", "POST"])
def register_request_view(request):
    """UC-AUTH-02: Public registration request form for Veterinarians, Farmers, and Clinics."""
    errors = {}
    data = request.POST if request.method == "POST" else {"role": request.GET.get("role", "vet")}
    if request.method == "POST":
        username = (data.get("username") or "").strip()
        full_name = (data.get("full_name") or "").strip()
        role = (data.get("role") or "vet").strip()
        phone = (data.get("phone") or "").strip()
        email = (data.get("email") or "").strip()
        wilaya = (data.get("wilaya") or "").strip()
        clinic_name = (data.get("clinic_name") or "").strip()
        license_number = (data.get("license_number") or "").strip()
        specialty = (data.get("specialty") or "").strip()
        farm_address = (data.get("farm_address") or "").strip()
        livestock_species = (data.get("livestock_species") or "").strip()
        raw_herd_size = (data.get("herd_size") or "").strip()
        herd_size = int(raw_herd_size) if raw_herd_size.isdigit() else None
        password = data.get("password") or ""
        cert_file = request.FILES.get("certificate_file")

        if not username:
            errors["username"] = _("Ce champ est obligatoire.")
        elif User.objects.filter(username=username).exists() or RegistrationRequest.objects.filter(username=username).exists():
            errors["username"] = _("Ce nom d'utilisateur est déjà utilisé.")
        if not full_name:
            errors["full_name"] = _("Ce champ est obligatoire.")
        if not phone:
            errors["phone"] = _("Ce champ est obligatoire.")
        if not wilaya:
            errors["wilaya"] = _("Ce champ est obligatoire.")
        if len(password) < 6:
            errors["password"] = _("Le mot de passe doit contenir au moins 6 caractères.")
        if role not in dict(RegistrationRequest.Role.choices):
            errors["role"] = _("Rôle invalide.")

        cert_filename = ""
        cert_mime = ""
        cert_b64 = ""
        if cert_file:
            if cert_file.size > 5 * 1024 * 1024:
                errors["certificate_file"] = _("Le fichier ne doit pas dépasser 5 Mo.")
            else:
                cert_filename = cert_file.name
                cert_mime = getattr(cert_file, "content_type", "") or "application/octet-stream"
                cert_b64 = base64.b64encode(cert_file.read()).decode("ascii")

        if not errors:
            RegistrationRequest.objects.create(
                username=username,
                full_name=full_name,
                role=role,
                phone=phone,
                email=email,
                wilaya=wilaya,
                clinic_name=clinic_name,
                license_number=license_number,
                specialty=specialty,
                farm_address=farm_address,
                livestock_species=livestock_species,
                herd_size=herd_size,
                certificate_filename=cert_filename,
                certificate_mime=cert_mime,
                certificate_data=cert_b64,
                password_hash=make_password(password),
                status=RegistrationRequest.Status.PENDING,
            )
            messages.success(
                request,
                _("Votre demande d'inscription a été envoyée. Votre compte reste en attente jusqu'à validation par l'administrateur."),
            )
            return redirect("login")

    return render(
        request,
        "registration/register.html",
        {
            "data": data,
            "errors": errors,
            "roles": RegistrationRequest.Role.choices,
            "clinics": Clinic.objects.all(),
        },
    )


@admin_required
def admin_registration_certificate(request, reg_id):
    """Serve or preview the scanned certificate uploaded with a RegistrationRequest."""
    reg = get_object_or_404(RegistrationRequest, pk=reg_id)
    if not reg.certificate_data:
        return HttpResponse(_("Aucun certificat scanné joint à cette demande."), status=404)
    raw = base64.b64decode(reg.certificate_data)
    mime = reg.certificate_mime or "image/svg+xml"
    resp = HttpResponse(raw, content_type=mime)
    resp["Content-Disposition"] = f'inline; filename="{reg.certificate_filename or "certificate"}"'
    return resp


@admin_required
def admin_dashboard(request):
    """Administrator Workspace Dashboard (UML Section 1)."""
    pending_qs = RegistrationRequest.objects.filter(status=RegistrationRequest.Status.PENDING)
    kpis = {
        "pending_registrations": pending_qs.count(),
        "clinics": Clinic.objects.count(),
        "vets": VetProfile.objects.count(),
        "farmers": Farmer.objects.count(),
        "animals": Animal.objects.count(),
        "active_campaigns": Campaign.objects.filter(status=Campaign.Status.ACTIVE).count(),
        "batches": MockBatch.objects.count(),
        "users": User.objects.count(),
    }
    recent_ops = OperationLog.objects.select_related("user")[:8]
    recent_reviews = RegistrationRequest.objects.exclude(status=RegistrationRequest.Status.PENDING).select_related("reviewed_by")[:6]

    wilaya_map = {}
    for c in Clinic.objects.annotate(vet_count=Count("vets", distinct=True), camp_count=Count("campaigns", distinct=True)):
        w = c.wilaya or "—"
        entry = wilaya_map.setdefault(w, {"wilaya": w, "clinics": 0, "vets": 0, "farmers": 0, "animals": 0, "campaigns": 0})
        entry["clinics"] += 1
        entry["vets"] += c.vet_count
        entry["campaigns"] += c.camp_count
    for f in Farmer.objects.annotate(animal_count=Count("animals", distinct=True)):
        w = f.wilaya or "—"
        entry = wilaya_map.setdefault(w, {"wilaya": w, "clinics": 0, "vets": 0, "farmers": 0, "animals": 0, "campaigns": 0})
        entry["farmers"] += 1
        entry["animals"] += f.animal_count
    max_animals = max((row["animals"] for row in wilaya_map.values()), default=1) or 1
    for row in wilaya_map.values():
        row["bar_pct"] = max(8, round((row["animals"] * 100) / max_animals)) if row["animals"] else 4
    wilaya_breakdown = sorted(wilaya_map.values(), key=lambda x: (-x["animals"], x["wilaya"]))


    q = (request.GET.get("q") or "").strip()
    search_results = None
    if q:
        search_results = {
            "farmers": list(Farmer.objects.select_related("clinic").filter(Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(wilaya__icontains=q))[:10]),
            "clinics": list(Clinic.objects.filter(Q(name__icontains=q) | Q(wilaya__icontains=q))[:10]),
            "campaigns": list(Campaign.objects.select_related("clinic").filter(Q(name__icontains=q) | Q(location__icontains=q) | Q(target_species__icontains=q))[:10]),
            "users": list(User.objects.filter(Q(username__icontains=q) | Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(email__icontains=q))[:10]),
        }

    return render(
        request,
        "admin_portal/dashboard.html",
        {
            "kpis": kpis,
            "pending_list": pending_qs[:5],
            "recent_ops": recent_ops,
            "recent_reviews": recent_reviews,
            "wilaya_breakdown": wilaya_breakdown,
            "q": q,
            "search_results": search_results,
        },
    )


@admin_required
def admin_export_csv(request):
    """Export platform Wilaya & Clinic summary as UTF-8 CSV."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="anicar-platform-summary.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["Type", "ID", "Name", "Wilaya", "Clinic / Role", "Phone / Species", "Status / Count"])
    for c in Clinic.objects.annotate(farmer_count=Count("farmers", distinct=True)):
        writer.writerow(["Clinic", c.pk, c.name, c.wilaya, "—", c.phone, f"{c.farmer_count} farmers"])
    for f in Farmer.objects.select_related("clinic").annotate(animal_count=Count("animals", distinct=True)):
        writer.writerow(["Farmer", f.pk, f.full_name, f.wilaya, f.clinic.name if f.clinic else "—", f.phone, f"{f.animal_count} animals"])
    for camp in Campaign.objects.select_related("clinic"):
        writer.writerow(["Campaign", camp.pk, camp.name, camp.location or "—", camp.clinic.name if camp.clinic else "—", camp.target_species, camp.status])
    return response


@admin_required
@require_http_methods(["POST"])
def admin_seed_demo(request):
    """Re-seed or synchronize demo data from the Admin Portal."""
    call_command("seed_demo")
    messages.success(request, _("Données de démonstration synchronisées avec succès."))
    return redirect("admin_dashboard")


@admin_required
@require_http_methods(["GET", "POST"])
def admin_registrations(request):
    """UC-ADMIN-01: Validate registrations (approve or reject with reason)."""
    if request.method == "POST":
        reg = get_object_or_404(RegistrationRequest, pk=request.POST.get("reg_id"))
        action = request.POST.get("action")
        if action == "approve":
            clinic = None
            if reg.clinic_name:
                clinic, _created = Clinic.objects.get_or_create(
                    name=reg.clinic_name,
                    defaults={"wilaya": reg.wilaya, "phone": reg.phone},
                )
            elif reg.role in (RegistrationRequest.Role.VETERINARIAN, RegistrationRequest.Role.FARMER):
                clinic = Clinic.objects.first() or Clinic.objects.create(name=f"{reg.wilaya} Veterinary Clinic", wilaya=reg.wilaya)

            if reg.role in (RegistrationRequest.Role.VETERINARIAN, RegistrationRequest.Role.FARMER):
                parts = reg.full_name.split(" ", 1)
                first_name = parts[0]
                last_name = parts[1] if len(parts) > 1 else ""
                user, created = User.objects.get_or_create(
                    username=reg.username,
                    defaults={"first_name": first_name, "last_name": last_name, "email": reg.email, "is_active": True},
                )
                if created and reg.password_hash:
                    user.password = reg.password_hash
                user.is_active = True
                user.save()
                reg.user = user

                if reg.role == RegistrationRequest.Role.VETERINARIAN and clinic:
                    VetProfile.objects.get_or_create(
                        user=user,
                        defaults={"clinic": clinic, "license_number": reg.license_number},
                    )
                elif reg.role == RegistrationRequest.Role.FARMER and clinic:
                    farmer_obj, _created_farmer = Farmer.objects.get_or_create(
                        full_name=reg.full_name,
                        defaults={"phone": reg.phone, "email": reg.email, "wilaya": reg.wilaya, "clinic": clinic, "user": user},
                    )
                    if not farmer_obj.user_id:
                        farmer_obj.user = user
                        farmer_obj.save(update_fields=["user"])

            reg.status = RegistrationRequest.Status.ACTIVE
            reg.rejection_reason = ""
            reg.reviewed_by = request.user
            reg.reviewed_at = timezone.now()
            reg.save()
            messages.success(request, _("Inscription approuvée et compte activé."))
            return redirect("admin_registrations")

        elif action == "reject":
            reason = (request.POST.get("rejection_reason") or "").strip() or _("Informations incomplètes ou non vérifiées.")
            reg.status = RegistrationRequest.Status.REJECTED
            reg.rejection_reason = reason
            reg.reviewed_by = request.user
            reg.reviewed_at = timezone.now()
            if reg.user_id:
                reg.user.is_active = False
                reg.user.save(update_fields=["is_active"])
            reg.save()
            messages.warning(request, _("Inscription rejetée."))
            return redirect("admin_registrations")

    status_filter = request.GET.get("status", "pending")
    role_filter = request.GET.get("role", "")
    qs = RegistrationRequest.objects.select_related("reviewed_by", "user")
    if status_filter and status_filter != "all":
        qs = qs.filter(status=status_filter)
    if role_filter:
        qs = qs.filter(role=role_filter)

    return render(
        request,
        "admin_portal/registrations.html",
        {
            "registrations": qs,
            "status_filter": status_filter,
            "role_filter": role_filter,
            "statuses": RegistrationRequest.Status.choices,
            "roles": RegistrationRequest.Role.choices,
        },
    )


@admin_required
@require_http_methods(["GET", "POST"])
def admin_users(request):
    """UC-ADMIN-02: Suspend or reactivate a user account."""
    if request.method == "POST":
        target = get_object_or_404(User, pk=request.POST.get("user_id"))
        if target.pk == request.user.pk or target.is_superuser:
            messages.error(request, _("Impossible de suspendre un compte super-administrateur."))
        else:
            target.is_active = not target.is_active
            target.save(update_fields=["is_active"])
            if hasattr(target, "registration_record") and target.registration_record:
                target.registration_record.status = (
                    RegistrationRequest.Status.ACTIVE if target.is_active else RegistrationRequest.Status.SUSPENDED
                )
                target.registration_record.save(update_fields=["status"])
            messages.success(
                request,
                _("Compte réactivé.") if target.is_active else _("Compte suspendu."),
            )
        return redirect("admin_users")

    users = User.objects.select_related("vet_profile__clinic", "registration_record").order_by("username")
    user_rows = []
    for u in users:
        if u.is_superuser or u.is_staff:
            role_label = _("Administrateur")
            clinic_name = "—"
            license_no = "—"
        elif hasattr(u, "vet_profile"):
            role_label = _("Vétérinaire")
            clinic_name = u.vet_profile.clinic.name
            license_no = u.vet_profile.license_number or "—"
        else:
            role_label = _("Agriculteur")
            clinic_name = "—"
            license_no = "—"
        user_rows.append({
            "user": u,
            "full_name": u.get_full_name() or u.username,
            "role_label": role_label,
            "clinic_name": clinic_name,
            "license_no": license_no,
        })

    return render(request, "admin_portal/users.html", {"user_rows": user_rows})


@admin_required
@require_http_methods(["GET", "POST"])
def admin_clinics(request):
    """Administrator Clinics Directory & Creation."""
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        wilaya = (request.POST.get("wilaya") or "").strip()
        phone = (request.POST.get("phone") or "").strip()
        address = (request.POST.get("address") or "").strip()
        if name:
            Clinic.objects.get_or_create(
                name=name,
                defaults={"wilaya": wilaya, "phone": phone, "address": address},
            )
            messages.success(request, _("Clinique enregistrée."))
            return redirect("admin_clinics")
        messages.error(request, _("Le nom de la clinique est obligatoire."))

    clinics = Clinic.objects.annotate(
        vet_count=Count("vets", distinct=True),
        farmer_count=Count("farmers", distinct=True),
        campaign_count=Count("campaigns", distinct=True),
    ).prefetch_related("vets__user")
    return render(request, "admin_portal/clinics.html", {"clinics": clinics})


@admin_required
@require_http_methods(["GET", "POST"])
def admin_platform_status(request):
    """UC-ADMIN-03: Inspect platform operational status (microservices, RabbitMQ broker, Consul, health checks)."""
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "async_report":
            camp_id = int(request.POST.get("campaign_id") or 1)
            lang = request.POST.get("lang") or "ar"
            pub = amqp_client.publish_event(
                "reports.generate_pdf",
                {
                    "campaign_id": camp_id,
                    "basis": "presented",
                    "lang": lang,
                    "requested_by": request.user.username,
                    "summary": f"Async PDF generation for Campaign #{camp_id} ({lang.upper()})",
                },
                queue_hint=amqp_client.QUEUE_REPORTS_PDF,
            )
            OperationLog.objects.create(
                key=uuid.uuid4(),
                user=request.user,
                kind="async_report",
                summary=f"RabbitMQ reports.generate_pdf (Campaign #{camp_id}, {lang.upper()}) [{pub['transport']}]",
                status=OperationLog.SUCCEEDED,
            )
            messages.success(
                request,
                _("Tâche asynchrone de génération PDF publiée sur RabbitMQ (file: reports.pdf_jobs · ID: %(eid)s).")
                % {"eid": pub["event"]["event_id"]},
            )
            return redirect("admin_platform_status")
        elif action == "async_case_event":
            farmer = Farmer.objects.select_related("clinic").first()
            pub = amqp_client.publish_event(
                "requests.appointment.created",
                {
                    "farmer_id": farmer.pk if farmer else 1,
                    "farmer_name": farmer.full_name if farmer else "Karim Haddad",
                    "clinic_id": farmer.clinic_id if (farmer and farmer.clinic_id) else 1,
                    "request_type": "vaccination",
                    "subject": "Autumn FMD Campaign — Async RabbitMQ Case Request",
                    "description": "Asynchronous sanitary case sync via RabbitMQ (requests.case_sync)",
                    "summary": f"Async Case Sync for {farmer.full_name if farmer else 'Karim Haddad'}",
                },
                queue_hint=amqp_client.QUEUE_REQUESTS_SYNC,
            )
            OperationLog.objects.create(
                key=uuid.uuid4(),
                user=request.user,
                kind="async_case",
                summary=f"RabbitMQ requests.appointment.created ({farmer.full_name if farmer else 'Farmer #1'}) [{pub['transport']}]",
                status=OperationLog.SUCCEEDED,
            )
            messages.success(
                request,
                _("Événement asynchrone de dossier publié sur RabbitMQ (file: requests.case_sync · ID: %(eid)s).")
                % {"eid": pub["event"]["event_id"]},
            )
            return redirect("admin_platform_status")

    services_status = []
    consul_reachable = False
    try:
        catalog = consul_client._call("GET", "/v1/catalog/services", timeout=2)
        consul_reachable = catalog is not None
    except Exception:
        consul_reachable = False

    for svc_name, description in [
        ("accounts", _("Service d'authentification & jetons signés (JWT / Rôles)")),
        ("vet", _("Application REST métier, Registre, Stock & UI")),
        ("reports", _("Service Rapports PDF WeasyPrint & Archives (FP6 / Annexe 1)")),
        ("requests", _("Service Demandes & Suivi des Dossiers (Case / CaseUpdate)")),
    ]:
        if consul_reachable:
            try:
                found = consul_client.discover(svc_name)
                if found:
                    services_status.append({
                        "name": svc_name,
                        "description": description,
                        "status": "passing",
                        "endpoint": f"{found[0]}:{found[1]}",
                    })
                else:
                    services_status.append({
                        "name": svc_name,
                        "description": description,
                        "status": "degraded",
                        "endpoint": "Not registered",
                    })
            except Exception:
                services_status.append({
                    "name": svc_name,
                    "description": description,
                    "status": "degraded",
                    "endpoint": "Unreachable",
                })
        else:
            services_status.append({
                "name": svc_name,
                "description": description,
                "status": "local" if svc_name == "vet" else "standalone",
                "endpoint": "127.0.0.1 (Local Dev Mode)" if svc_name == "vet" else "Docker / Consul offline",
            })

    db_ok = True
    db_engine = connection.vendor
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        db_ok = False

    broker_health = amqp_client.check_broker_health()
    amqp_events = amqp_client.get_recent_events()[:12]

    stored_reports = []
    remote_cases = []
    if consul_reachable:
        try:
            st_code, rep_payload = consul_client.call_service("reports", "stored", timeout=2)
            if st_code == 200 and isinstance(rep_payload, dict):
                stored_reports = rep_payload.get("reports", [])[:8]
        except Exception:
            pass
        try:
            tok = issue_local_accounts_token(request.user, role="administrator", clinic_id=None, status="active")
            st_code, req_payload = consul_client.call_service(
                "requests",
                "cases",
                headers={"Authorization": f"Bearer {tok}"},
                timeout=2,
            )
            if st_code == 200 and isinstance(req_payload, dict):
                remote_cases = req_payload.get("cases", [])[:8]
        except Exception:
            pass

    recent_ops = OperationLog.objects.select_related("user")[:15]
    return render(
        request,
        "admin_portal/status.html",
        {
            "consul_reachable": consul_reachable,
            "services_status": services_status,
            "broker_health": broker_health,
            "amqp_events": amqp_events,
            "stored_reports": stored_reports,
            "remote_cases": remote_cases,
            "campaigns": Campaign.objects.all()[:6],
            "db_ok": db_ok,
            "db_engine": db_engine,
            "recent_ops": recent_ops,
        },
    )



@login_required
def farmer_home(request):
    """Dedicated DrPaws-style Botanical Sage Farmer Home Page before entering the daily workplace."""
    farmer = farmer_for_user(request.user)
    if not farmer and is_vet_or_admin(request.user):
        farmer_id = request.GET.get("farmer_id")
        farmer = Farmer.objects.filter(pk=farmer_id).first() if farmer_id else Farmer.objects.first()
    if not farmer:
        raise PermissionDenied

    animals = list(farmer.animals.all())
    animal_ids = {str(a.pk) for a in animals}
    animal_tags = {a.tag_number for a in animals}
    vaccs = list(MockVaccination.objects.filter(farmer_id=farmer.pk))
    vaccinated = set()
    for v in vaccs:
        key = str(v.animal_id)
        if key in animal_ids or key in animal_tags:
            vaccinated.add(key)
    coverage_pct = round((len(vaccinated) * 100) / len(animals)) if animals else 0
    upcoming_appts = VetAppointment.objects.filter(
        farmer=farmer,
        status__in=[VetAppointment.Status.PENDING, VetAppointment.Status.SCHEDULED],
    ).count()
    return render(
        request,
        "farmer_portal/home.html",
        {
            "farmer": farmer,
            "stats": {
                "animals": len(animals),
                "vaccinations": len(vaccs),
                "coverage_pct": min(coverage_pct, 100),
                "upcoming_appts": upcoming_appts,
            },
        },
    )


@login_required
def farmer_booklet(request):
    """UC-FARM-01: Farmer Digital Vaccination Booklet (holding census, animals, and vaccination history)."""
    farmer = farmer_for_user(request.user)
    if not farmer and is_vet_or_admin(request.user):
        farmer_id = request.GET.get("farmer_id")
        farmer = Farmer.objects.filter(pk=farmer_id).first() if farmer_id else Farmer.objects.first()
    if not farmer:
        raise PermissionDenied

    animals = list(farmer.animals.all())
    animal_by_id = {str(a.pk): a for a in animals}
    animal_by_tag = {a.tag_number: a for a in animals}
    campaigns_by_id = {c.pk: c for c in Campaign.objects.all()}

    vaccinations_qs = MockVaccination.objects.filter(farmer_id=farmer.pk).select_related("batch").order_by("-vaccination_date", "-id")
    vaccinations = []
    vaccinated_animal_keys = set()
    for v in vaccinations_qs:
        animal_obj = animal_by_id.get(str(v.animal_id)) or animal_by_tag.get(str(v.animal_id))
        if animal_obj:
            vaccinated_animal_keys.add(animal_obj.pk)
        camp = campaigns_by_id.get(v.campaign_id)
        vaccinations.append({
            "id": v.id,
            "animal_tag": animal_obj.tag_number if animal_obj else v.animal_id,
            "species": animal_obj.species if animal_obj else "—",
            "vaccine_name": v.batch.vaccine_name,
            "lot_number": v.batch.lot_number,
            "campaign_name": camp.name if camp else "—",
            "vaccination_date": v.vaccination_date,
            "doses_administered": v.doses_administered,
            "next_due_date": v.next_due_date,
            "status": v.status,
            "notes": v.notes,
        })

    species_summary = {}
    for a in animals:
        entry = species_summary.setdefault(a.species, {"species": a.species, "total": 0, "vaccinated": 0})
        entry["total"] += 1
        if a.pk in vaccinated_animal_keys:
            entry["vaccinated"] += 1

    censuses = list(farmer.censuses.select_related("campaign").prefetch_related("lines").all())
    total_animals = len(animals)
    vaccinated_count = len(vaccinated_animal_keys)
    coverage_pct = round((vaccinated_count * 100) / total_animals) if total_animals else 0

    today = date.today()
    soon_cutoff = today + timedelta(days=30)
    booster_alerts = [
        v for v in vaccinations
        if v.get("next_due_date") and v["next_due_date"] <= soon_cutoff
    ]

    context = {
        "farmer": farmer,
        "animals": animals,
        "censuses": censuses,
        "vaccinations": vaccinations,
        "species_summary": list(species_summary.values()),
        "total_animals": total_animals,
        "vaccinated_animals_count": vaccinated_count,
        "coverage_pct": coverage_pct,
        "booster_alerts": booster_alerts,
        "total_doses": sum(v["doses_administered"] for v in vaccinations),
        "notifications": list(farmer.appointments.filter(farmer_notified=True).select_related("clinic", "animal")[:5]),
        "upcoming_appointments": list(
            farmer.appointments.filter(status__in=["pending", "scheduled"]).select_related("clinic", "animal")[:5]
        ),
    }
    if request.GET.get("format") == "pdf":
        return render_pdf(request, "farmer_portal/booklet.html", context, filename=f"booklet-farmer-{farmer.pk}.pdf")
    return render(request, "farmer_portal/booklet.html", context)


@login_required
def farmer_animal_certificate(request, animal_pk):
    """Downloadable / printable individual Animal Vaccination Certificate (HTML or PDF)."""
    farmer = farmer_for_user(request.user)
    if is_vet_or_admin(request.user):
        animal = get_object_or_404(Animal.objects.select_related("farmer__clinic"), pk=animal_pk)
        farmer = animal.farmer
    else:
        if not farmer:
            raise PermissionDenied
        animal = get_object_or_404(Animal.objects.select_related("farmer__clinic"), pk=animal_pk, farmer=farmer)

    campaigns_by_id = {c.pk: c for c in Campaign.objects.all()}
    records = []
    for v in MockVaccination.objects.filter(farmer_id=farmer.pk, animal_id=animal.pk).select_related("batch").order_by("-vaccination_date"):
        camp = campaigns_by_id.get(v.campaign_id)
        records.append({
            "date": v.vaccination_date,
            "vaccine": v.batch.vaccine_name,
            "lot": v.batch.lot_number,
            "campaign": camp.name if camp else "—",
            "doses": v.doses_administered,
            "next_due_date": v.next_due_date,
            "status": v.status,
        })

    context = {
        "farmer": farmer,
        "animal": animal,
        "records": records,
        "issued_date": date.today(),
        "certificate_code": f"CERT-DZ-{farmer.pk:03d}-{animal.pk:04d}",
    }
    if request.GET.get("format", "pdf") == "pdf":
        return render_pdf(
            request,
            "farmer_portal/certificate.html",
            context,
            filename=f"certificate-animal-{animal.tag_number}.pdf",
        )
    return render(request, "farmer_portal/certificate.html", context)


@login_required
@require_http_methods(["GET", "POST"])
def farmer_animals(request):
    """Farmer self-service livestock management: view and register own animals."""
    farmer = farmer_for_user(request.user)
    if not farmer and is_vet_or_admin(request.user):
        farmer = Farmer.objects.first()
    if not farmer:
        raise PermissionDenied

    errors = {}
    data = request.POST if request.method == "POST" else {}
    if request.method == "POST":
        tag_number = (data.get("tag_number") or "").strip()
        species = (data.get("species") or "").strip()
        breed = (data.get("breed") or "").strip()
        birth_date = (data.get("birth_date") or "").strip() or None

        if not tag_number:
            errors["tag_number"] = _("Ce champ est obligatoire.")
        elif farmer.animals.filter(tag_number=tag_number).exists():
            errors["tag_number"] = _("Ce numéro existe déjà pour cet agriculteur.")
        if not species:
            errors["species"] = _("Ce champ est obligatoire.")

        if not errors:
            Animal.objects.create(
                farmer=farmer,
                tag_number=tag_number,
                species=species,
                breed=breed,
                birth_date=birth_date,
            )
            messages.success(request, _("Animal ajouté."))
            return redirect("farmer_animals")

    return render(
        request,
        "farmer_portal/animals.html",
        {
            "farmer": farmer,
            "animals": farmer.animals.all(),
            "errors": errors,
            "data": data,
            "species_choices": ["Cattle", "Sheep", "Goat", "Camel"],
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def farmer_appointments(request):
    """Farmer Vet Visit & Vaccination Booking + Real-time status & notification tracking."""
    farmer = farmer_for_user(request.user)
    if not farmer and is_vet_or_admin(request.user):
        farmer = Farmer.objects.first()
    if not farmer:
        raise PermissionDenied

    errors = {}
    data = request.POST if request.method == "POST" else {}
    if request.method == "POST":
        action = data.get("action", "create")
        if action == "dismiss_notifications":
            farmer.appointments.filter(farmer_notified=True).update(farmer_notified=False)
            messages.info(request, _("Notifications marquées comme lues."))
            return redirect("farmer_appointments")
        elif action == "cancel":
            appt = get_object_or_404(VetAppointment, pk=data.get("appointment_id"), farmer=farmer)
            if appt.status in (VetAppointment.Status.PENDING, VetAppointment.Status.SCHEDULED):
                appt.status = VetAppointment.Status.CANCELLED
                appt.farmer_notified = False
                appt.save(update_fields=["status", "farmer_notified"])
                messages.warning(request, _("Demande de rendez-vous annulée."))
            return redirect("farmer_appointments")
        else:
            request_type = (data.get("request_type") or VetAppointment.RequestType.VACCINATION).strip()
            clinic_id = data.get("clinic")
            animal_id = data.get("animal") or None
            campaign_id = data.get("campaign") or None
            preferred_date = (data.get("preferred_date") or "").strip()
            reason = (data.get("reason") or "").strip()

            clinic = Clinic.objects.filter(pk=clinic_id).first() if clinic_id else farmer.clinic
            if not preferred_date:
                errors["preferred_date"] = _("Ce champ est obligatoire.")
            if not reason:
                errors["reason"] = _("Ce champ est obligatoire.")
            if request_type not in dict(VetAppointment.RequestType.choices):
                errors["request_type"] = _("Type de demande invalide.")

            if not errors:
                animal_obj = farmer.animals.filter(pk=animal_id).first() if animal_id else None
                campaign_obj = Campaign.objects.filter(pk=campaign_id).first() if campaign_id else None
                VetAppointment.objects.create(
                    farmer=farmer,
                    clinic=clinic,
                    animal=animal_obj,
                    campaign=campaign_obj,
                    request_type=request_type,
                    preferred_date=preferred_date,
                    reason=reason,
                    status=VetAppointment.Status.PENDING,
                )
                # Publish asynchronous event to RabbitMQ (`requests.case_sync`) for the Requests worker
                amqp_client.publish_event(
                    "requests.appointment.created",
                    {
                        "farmer_id": farmer.pk,
                        "farmer_user_id": request.user.pk,
                        "farmer_name": farmer.full_name,
                        "clinic_id": clinic.pk if clinic else 1,
                        "animal_tag": animal_obj.tag_number if animal_obj else "",
                        "species": animal_obj.species if animal_obj else "",
                        "request_type": request_type,
                        "subject": f"{request_type.title()} — {farmer.full_name}",
                        "description": reason,
                        "preferred_date": str(preferred_date),
                        "summary": f"Farmer visit request ({request_type}) for {farmer.full_name}",
                    },
                    queue_hint=amqp_client.QUEUE_REQUESTS_SYNC,
                )
                # Also sync to the standalone Requests microservice (`services/requests`) via Consul when running

                try:
                    found_req = consul_client.discover("requests")
                    if found_req:
                        tok = issue_local_accounts_token(
                            request.user,
                            role="farmer",
                            clinic_id=clinic.pk if clinic else None,
                            status="active",
                        )
                        req_payload = json.dumps({
                            "farmer_id": farmer.pk,
                            "farmer_name": farmer.full_name,
                            "clinic_id": clinic.pk if clinic else 1,
                            "animal_id": animal_obj.pk if animal_obj else None,
                            "campaign_id": campaign_obj.pk if campaign_obj else None,
                            "case_type": request_type,
                            "priority": "urgent" if request_type == "emergency" else "normal",
                            "preferred_date": str(preferred_date),
                            "symptoms": reason,
                        }).encode("utf-8")
                        http_req = urllib.request.Request(
                            f"http://{found_req[0]}:{found_req[1]}/cases",
                            data=req_payload,
                            headers={"Content-Type": "application/json", "Authorization": f"Bearer {tok}"},
                            method="POST",
                        )
                        urllib.request.urlopen(http_req, timeout=2).read()
                except Exception:
                    pass
                messages.success(
                    request,
                    _("Votre demande de visite vétérinaire a été envoyée à la clinique."),
                )
                return redirect("farmer_appointments")

    notifications = list(farmer.appointments.filter(farmer_notified=True).select_related("clinic", "animal"))
    appointments = farmer.appointments.select_related("clinic", "animal", "campaign").all()
    return render(
        request,
        "farmer_portal/appointments.html",
        {
            "farmer": farmer,
            "appointments": appointments,
            "notifications": notifications,
            "clinics": Clinic.objects.all(),
            "animals": farmer.animals.all(),
            "campaigns": Campaign.objects.filter(status__in=["active", "planned"]),
            "request_types": VetAppointment.RequestType.choices,
            "errors": errors,
            "data": data,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def farmer_profile(request):
    """Farmer Workspace: Holding & Clinic Profile (editable by the Farmer)."""
    farmer = farmer_for_user(request.user)
    if not farmer and is_vet_or_admin(request.user):
        farmer = Farmer.objects.first()
    if not farmer:
        raise PermissionDenied

    if request.method == "POST":
        phone = (request.POST.get("phone") or "").strip()
        email = (request.POST.get("email") or "").strip()
        wilaya = (request.POST.get("wilaya") or "").strip()
        address = (request.POST.get("address") or "").strip()
        clinic_id = request.POST.get("clinic")
        if phone and wilaya:
            farmer.phone = phone
            farmer.email = email
            farmer.wilaya = wilaya
            farmer.address = address
            if clinic_id and Clinic.objects.filter(pk=clinic_id).exists():
                farmer.clinic_id = int(clinic_id)
            farmer.save()
            messages.success(request, _("Profil de l'exploitation mis à jour."))
            return redirect("farmer_profile")

    return render(
        request,
        "farmer_portal/profile.html",
        {
            "farmer": farmer,
            "clinic": farmer.clinic,
            "clinics": Clinic.objects.all(),
            "animals_count": farmer.animals.count(),
        },
    )
