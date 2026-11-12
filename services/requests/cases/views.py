import json
from datetime import date

from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

import token_auth
from .models import Case, CaseUpdate


def _json_body(request):
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _parse_date(val):
    if not val:
        return None
    try:
        return date.fromisoformat(str(val))
    except ValueError:
        return None


def _update_json(u):
    return {
        "id": u.id,
        "case_id": u.case_id,
        "author_user_id": u.author_user_id,
        "author_role": u.author_role,
        "author_name": u.author_name,
        "message": u.message,
        "new_status": u.new_status,
        "created_at": u.created_at.isoformat(),
    }


def _case_json(c, include_updates=True):
    payload = {
        "id": c.id,
        "farmer_id": c.farmer_id,
        "farmer_user_id": c.farmer_user_id,
        "farmer_name": c.farmer_name,
        "clinic_id": c.clinic_id,
        "animal_tag": c.animal_tag,
        "species": c.species,
        "request_type": c.request_type,
        "subject": c.subject,
        "description": c.description,
        "preferred_date": c.preferred_date.isoformat() if c.preferred_date else None,
        "status": c.status,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
    }
    if include_updates:
        payload["updates"] = [_update_json(u) for u in c.updates.all()]
    return payload


def _can_access_case(claims, case_obj):
    role = claims.get("role")
    if role == "administrator":
        return True
    if role == "veterinarian":
        clinic_id = claims.get("clinic_id")
        return clinic_id is None or case_obj.clinic_id == clinic_id
    if role == "farmer":
        user_id = claims.get("user_id")
        farmer_id = claims.get("farmer_id")
        if case_obj.farmer_user_id is not None and user_id is not None:
            return case_obj.farmer_user_id == user_id
        if farmer_id is not None:
            return case_obj.farmer_id == farmer_id
        return case_obj.farmer_id == user_id
    return False


@csrf_exempt
@require_http_methods(["GET", "POST"])
@token_auth.require_token()
def cases_view(request):
    claims = request.token_claims
    role = claims.get("role")

    if request.method == "GET":
        qs = Case.objects.prefetch_related("updates").all()
        if role == "farmer":
            user_id = claims.get("user_id")
            req_farmer_id = request.GET.get("farmer_id")
            if req_farmer_id and req_farmer_id.isdigit():
                # Ensure farmer cannot query another farmer's records if farmer_user_id is set
                qs = qs.filter(farmer_id=int(req_farmer_id))
                if user_id is not None:
                    qs = qs.exclude(farmer_user_id__isnull=False).union(
                        Case.objects.filter(farmer_id=int(req_farmer_id), farmer_user_id=user_id)
                    )
                    # Simpler & strict: filter by farmer_user_id=user_id OR (farmer_user_id__isnull=True and farmer_id=user_id)
                    qs = Case.objects.prefetch_related("updates").filter(farmer_user_id=user_id)
                    if not qs.exists() and int(req_farmer_id) == user_id:
                        qs = Case.objects.prefetch_related("updates").filter(farmer_id=user_id)
            else:
                qs = qs.filter(farmer_user_id=user_id)
        elif role == "veterinarian":
            clinic_id = claims.get("clinic_id")
            if clinic_id:
                qs = qs.filter(clinic_id=clinic_id)
            if request.GET.get("farmer_id", "").isdigit():
                qs = qs.filter(farmer_id=int(request.GET["farmer_id"]))
        else:  # administrator
            if request.GET.get("clinic_id", "").isdigit():
                qs = qs.filter(clinic_id=int(request.GET["clinic_id"]))
            if request.GET.get("farmer_id", "").isdigit():
                qs = qs.filter(farmer_id=int(request.GET["farmer_id"]))

        if request.GET.get("status"):
            qs = qs.filter(status=request.GET["status"])

        return JsonResponse({"cases": [_case_json(c) for c in qs]})

    # POST: Create a new Case
    data = _json_body(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    subject = (data.get("subject") or "").strip()
    description = (data.get("description") or "").strip()
    if not subject or not description:
        return JsonResponse({"error": "subject and description are required."}, status=400)

    farmer_id = data.get("farmer_id") or claims.get("farmer_id") or claims.get("user_id")
    if not isinstance(farmer_id, int) or farmer_id < 1:
        return JsonResponse({"error": "farmer_id must be a positive integer."}, status=400)

    farmer_user_id = claims.get("user_id") if role == "farmer" else data.get("farmer_user_id")
    clinic_id = data.get("clinic_id") or claims.get("clinic_id") or 1
    request_type = (data.get("request_type") or Case.RequestType.VISIT).strip().lower()
    if request_type not in dict(Case.RequestType.choices):
        request_type = Case.RequestType.VISIT

    with transaction.atomic():
        case_obj = Case.objects.create(
            farmer_id=farmer_id,
            farmer_user_id=farmer_user_id,
            farmer_name=(data.get("farmer_name") or claims.get("full_name") or claims.get("username") or "").strip(),
            clinic_id=int(clinic_id),
            animal_tag=(data.get("animal_tag") or "").strip(),
            species=(data.get("species") or "").strip(),
            request_type=request_type,
            subject=subject,
            description=description,
            preferred_date=_parse_date(data.get("preferred_date")),
            status=Case.Status.OPEN,
        )
        CaseUpdate.objects.create(
            case=case_obj,
            author_user_id=claims.get("user_id") or farmer_id,
            author_role=role,
            author_name=(claims.get("full_name") or claims.get("username") or "Farmer").strip(),
            message=description,
            new_status=Case.Status.OPEN,
        )

    return JsonResponse(_case_json(case_obj), status=201)


@require_http_methods(["GET"])
@token_auth.require_token()
def case_detail_view(request, case_id):
    case_obj = Case.objects.prefetch_related("updates").filter(pk=case_id).first()
    if not case_obj:
        return JsonResponse({"error": "Case not found."}, status=404)
    if not _can_access_case(request.token_claims, case_obj):
        return JsonResponse({"error": "Forbidden: you cannot access another farmer's case."}, status=403)
    return JsonResponse(_case_json(case_obj))


@csrf_exempt
@require_http_methods(["POST"])
@token_auth.require_token()
def case_updates_view(request, case_id):
    case_obj = Case.objects.prefetch_related("updates").filter(pk=case_id).first()
    if not case_obj:
        return JsonResponse({"error": "Case not found."}, status=404)
    claims = request.token_claims
    if not _can_access_case(claims, case_obj):
        return JsonResponse({"error": "Forbidden: you cannot update another farmer's case."}, status=403)

    data = _json_body(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    message = (data.get("message") or "").strip()
    new_status = (data.get("new_status") or data.get("status") or "").strip().lower()
    if not message and not new_status:
        return JsonResponse({"error": "message or new_status is required."}, status=400)

    role = claims.get("role")
    if new_status:
        if new_status not in dict(Case.Status.choices):
            return JsonResponse({"error": "Invalid status value."}, status=400)
        if role == "farmer" and new_status not in (Case.Status.OPEN, Case.Status.CLOSED):
            return JsonResponse({"error": "Farmers can only reopen or close their own cases."}, status=403)

    with transaction.atomic():
        update_obj = CaseUpdate.objects.create(
            case=case_obj,
            author_user_id=claims.get("user_id") or 0,
            author_role=role,
            author_name=(claims.get("full_name") or claims.get("username") or role).strip(),
            message=message or f"Status updated to {new_status}",
            new_status=new_status,
        )
        if new_status:
            case_obj.status = new_status
            case_obj.save(update_fields=["status", "updated_at"])

    case_obj.refresh_from_db()
    return JsonResponse({"case": _case_json(case_obj), "update": _update_json(update_obj)}, status=201)
