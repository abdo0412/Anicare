from functools import wraps
import os
import socket

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_http_methods

import amqp_client
import consul_client
from mock_vet_api.models import MockBatch, MockVaccination
from registry.accounts_auth import issue_local_accounts_token, verify_accounts_token
from registry.models import Animal, Campaign, Clinic, Farmer, RegistrationRequest, VetAppointment, VetProfile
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
        return redirect("farmer_list")
    if is_farmer(request.user):
        return redirect("farmer_booklet")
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
    data = request.POST if request.method == "POST" else {}
    if request.method == "POST":
        username = (data.get("username") or "").strip()
        full_name = (data.get("full_name") or "").strip()
        role = (data.get("role") or "vet").strip()
        phone = (data.get("phone") or "").strip()
        email = (data.get("email") or "").strip()
        wilaya = (data.get("wilaya") or "").strip()
        clinic_name = (data.get("clinic_name") or "").strip()
        license_number = (data.get("license_number") or "").strip()
        password = data.get("password") or ""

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
        {"data": data, "errors": errors, "roles": RegistrationRequest.Role.choices},
    )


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
    wilaya_breakdown = sorted(wilaya_map.values(), key=lambda x: x["wilaya"])

    return render(
        request,
        "admin_portal/dashboard.html",
        {
            "kpis": kpis,
            "pending_list": pending_qs[:5],
            "recent_ops": recent_ops,
            "recent_reviews": recent_reviews,
            "wilaya_breakdown": wilaya_breakdown,
        },
    )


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
                clinic = Clinic.objects.first() or Clinic.objects.create(name=f"Clinique {reg.wilaya}", wilaya=reg.wilaya)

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
            amqp_client.publish_event(
                "registration.reviewed",
                {"username": reg.username, "role": reg.role, "status": reg.status},
            )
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
            amqp_client.publish_event(
                "registration.reviewed",
                {"username": reg.username, "role": reg.role, "status": reg.status, "reason": reason},
            )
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
            amqp_client.publish_event(
                "account.status_changed",
                {
                    "user_id": target.pk,
                    "username": target.username,
                    "role": "vet" if hasattr(target, "vet_profile") else "farmer",
                    "status": "active" if target.is_active else "suspended",
                },
            )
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
    """UC-ADMIN-03: Inspect platform operational status (microservices, RabbitMQ broker, health checks, activity)."""
    if request.method == "POST":
        ev = amqp_client.publish_event(
            "pipeline.async_test",
            {
                "triggered_by": request.user.username,
                "message": "Test de communication asynchrone RabbitMQ -> Worker",
            },
        )
        messages.success(
            request,
            _("Événement asynchrone publié dans la file '%(q)s' (mode : %(d)s).")
            % {"q": ev["queue"], "d": ev["delivery"]},
        )
        return redirect("admin_platform_status")

    services_status = []
    consul_reachable = False
    worker_endpoint = None
    try:
        catalog = consul_client._call("GET", "/v1/catalog/services", timeout=1.5)
        consul_reachable = catalog is not None
    except Exception:
        consul_reachable = False

    consul_host = os.environ.get("CONSUL_HOST", "localhost")
    consul_port = os.environ.get("CONSUL_PORT", "8500")
    serving_node = os.environ.get("NODE_NAME") or socket.gethostname()
    serving_address = os.environ.get("SERVICE_ADDRESS", "")

    for svc_name, description in [
        ("vet", _("Service Vétérinaire, Registre & Stock")),
        ("accounts", _("Service Comptes & Authentification")),
        ("worker", _("Worker Asynchrone & Notifications (RabbitMQ)")),
    ]:
        if consul_reachable:
            try:
                instances = consul_client.discover_all(svc_name)
                if instances:
                    endpoints = [f"{inst['address']}:{inst['port']}" for inst in instances]
                    if svc_name == "worker":
                        worker_endpoint = endpoints[0]
                    services_status.append({
                        "name": svc_name,
                        "description": description,
                        "status": "passing",
                        "endpoint": ", ".join(endpoints),
                        "instance_count": len(endpoints),
                    })
                else:
                    services_status.append({
                        "name": svc_name,
                        "description": description,
                        "status": "degraded",
                        "endpoint": "Not registered",
                        "instance_count": 0,
                    })
            except Exception:
                services_status.append({
                    "name": svc_name,
                    "description": description,
                    "status": "degraded",
                    "endpoint": "Unreachable",
                    "instance_count": 0,
                })
        else:
            services_status.append({
                "name": svc_name,
                "description": description,
                "status": "local" if svc_name == "vet" else "standalone",
                "endpoint": "127.0.0.1 (Local Dev Mode)" if svc_name == "vet" else "Docker / Consul offline",
                "instance_count": 1 if svc_name == "vet" else 0,
            })

    rabbitmq_status = amqp_client.broker_status(worker_endpoint=worker_endpoint)

    db_ok = True
    db_engine = connection.vendor
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        db_ok = False

    recent_ops = OperationLog.objects.select_related("user")[:20]
    return render(
        request,
        "admin_portal/status.html",
        {
            "consul_reachable": consul_reachable,
            "consul_endpoint": f"{consul_host}:{consul_port}",
            "serving_node": serving_node,
            "serving_address": serving_address,
            "services_status": services_status,
            "rabbitmq_status": rabbitmq_status,
            "db_ok": db_ok,
            "db_engine": db_engine,
            "recent_ops": recent_ops,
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

    context = {
        "farmer": farmer,
        "animals": animals,
        "vaccinations": vaccinations,
        "species_summary": list(species_summary.values()),
        "total_animals": len(animals),
        "vaccinated_animals_count": len(vaccinated_animal_keys),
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
            "species_choices": ["Bovin", "Ovin", "Caprin", "Camelin"],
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
                amqp_client.publish_event(
                    "appointment.requested",
                    {
                        "farmer": farmer.full_name,
                        "clinic": clinic.name if clinic else "",
                        "request_type": request_type,
                        "preferred_date": preferred_date,
                    },
                )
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
