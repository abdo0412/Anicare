import json

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.core import signing
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

import amqp_client
from .models import AccountProfile

User = get_user_model()
TOKEN_SALT = "anicar.accounts.token.v1"


def _json_body(request):
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _profile_payload(user, profile):
    return {
        "user_id": user.pk,
        "username": user.username,
        "email": user.email,
        "full_name": profile.full_name or user.get_full_name() or user.username,
        "role": profile.role,
        "status": profile.status,
        "clinic_id": profile.clinic_id,
        "wilaya": profile.wilaya,
        "license_number": profile.license_number,
    }


def issue_token(user, profile):
    claims = _profile_payload(user, profile)
    return signing.dumps(claims, salt=TOKEN_SALT)


def verify_token(token):
    max_age = getattr(settings, "TOKEN_MAX_AGE_SECONDS", 86400 * 7)
    return signing.loads(token, salt=TOKEN_SALT, max_age=max_age)


def _extract_bearer(request):
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    return (request.GET.get("token") or "").strip()


@csrf_exempt
@require_http_methods(["POST"])
def register_view(request):
    """UC-AUTH-02: Submit an account registration request (status starts as pending)."""
    data = _json_body(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    role = (data.get("role") or AccountProfile.Role.VET).strip().upper()
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip()
    phone = (data.get("phone") or "").strip()
    wilaya = (data.get("wilaya") or "").strip()
    clinic_id = data.get("clinic_id")
    license_number = (data.get("license_number") or "").strip()

    if not username or not password:
        return JsonResponse({"error": "username and password are required."}, status=400)
    if len(password) < 6:
        return JsonResponse({"error": "password must be at least 6 characters."}, status=400)
    if role not in dict(AccountProfile.Role.choices):
        return JsonResponse({"error": "role must be ADMIN, VET, or FARMER."}, status=400)

    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                is_active=False,
            )
            profile = AccountProfile.objects.create(
                user=user,
                role=role,
                status=AccountProfile.Status.PENDING,
                full_name=full_name,
                phone=phone,
                wilaya=wilaya,
                clinic_id=clinic_id if isinstance(clinic_id, int) else None,
                license_number=license_number,
            )
    except IntegrityError:
        return JsonResponse({"error": "username already exists."}, status=409)

    amqp_client.publish_event(
        "account.registered",
        {"user_id": user.pk, "username": user.username, "role": profile.role, "status": profile.status},
    )
    return JsonResponse(_profile_payload(user, profile), status=201)


@csrf_exempt
@require_http_methods(["POST"])
def login_view(request):
    """UC-AUTH-01: Authenticate user, enforce active account status, and return signed token with role & clinic_id."""
    data = _json_body(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    user = User.objects.filter(username=username).select_related("account_profile").first()
    if not user or not user.check_password(password):
        return JsonResponse({"error": "Invalid credentials."}, status=401)

    profile = getattr(user, "account_profile", None)
    if not profile:
        role = AccountProfile.Role.ADMIN if (user.is_superuser or user.is_staff) else AccountProfile.Role.VET
        status_val = AccountProfile.Status.ACTIVE if user.is_active else AccountProfile.Status.SUSPENDED
        profile = AccountProfile.objects.create(user=user, role=role, status=status_val)

    if profile.status != AccountProfile.Status.ACTIVE or not user.is_active:
        return JsonResponse(
            {
                "error": f"Account is not active (current status: {profile.status}).",
                "status": profile.status,
            },
            status=403,
        )

    token = issue_token(user, profile)
    return JsonResponse({"token": token, "user": _profile_payload(user, profile)})


@require_http_methods(["GET"])
def verify_view(request):
    """Verify a signed bearer token and return decoded identity claims."""
    token = _extract_bearer(request)
    if not token:
        return JsonResponse({"valid": False, "error": "Missing token."}, status=401)
    try:
        claims = verify_token(token)
    except signing.SignatureExpired:
        return JsonResponse({"valid": False, "error": "Token expired."}, status=401)
    except signing.BadSignature:
        return JsonResponse({"valid": False, "error": "Invalid token."}, status=401)

    user = User.objects.filter(pk=claims.get("user_id")).select_related("account_profile").first()
    if not user or not user.is_active:
        return JsonResponse({"valid": False, "error": "Account inactive."}, status=403)
    profile = getattr(user, "account_profile", None)
    if profile and profile.status != AccountProfile.Status.ACTIVE:
        return JsonResponse({"valid": False, "error": f"Account status is {profile.status}."}, status=403)

    return JsonResponse({"valid": True, "claims": _profile_payload(user, profile) if profile else claims})


@csrf_exempt
@require_http_methods(["POST"])
def status_update_view(request, user_id):
    """UC-ADMIN-01 / UC-ADMIN-02: Approve, reject, suspend, or reactivate an account."""
    data = _json_body(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    user = User.objects.filter(pk=user_id).select_related("account_profile").first()
    if not user:
        return JsonResponse({"error": "User not found."}, status=404)

    profile, _ = AccountProfile.objects.get_or_create(user=user)
    new_status = (data.get("status") or "").strip().lower()
    if new_status not in dict(AccountProfile.Status.choices):
        return JsonResponse({"error": "status must be invited, pending, active, or suspended."}, status=400)

    profile.status = new_status
    if "clinic_id" in data and isinstance(data["clinic_id"], int):
        profile.clinic_id = data["clinic_id"]
    if "rejection_reason" in data:
        profile.rejection_reason = str(data.get("rejection_reason") or "")[:250]
    profile.save()

    user.is_active = new_status == AccountProfile.Status.ACTIVE
    user.save(update_fields=["is_active"])
    amqp_client.publish_event(
        "account.status_changed",
        {"user_id": user.pk, "username": user.username, "role": profile.role, "status": profile.status},
    )
    return JsonResponse(_profile_payload(user, profile))


@require_http_methods(["GET"])
def accounts_list_view(request):
    """List accounts with optional status or role filter."""
    qs = AccountProfile.objects.select_related("user").all()
    role = (request.GET.get("role") or "").strip().upper()
    status_val = (request.GET.get("status") or "").strip().lower()
    if role:
        qs = qs.filter(role=role)
    if status_val:
        qs = qs.filter(status=status_val)
    return JsonResponse({"accounts": [_profile_payload(p.user, p) for p in qs]})
