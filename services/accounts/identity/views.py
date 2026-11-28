import json

from django.contrib.auth import get_user_model
from django.core import signing
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

import amqp_client
import token_auth
from .models import AccountProfile


User = get_user_model()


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
        "role": token_auth.normalize_role(profile.role),
        "status": profile.status,
        "clinic_id": profile.clinic_id,
        "wilaya": profile.wilaya,
        "phone": profile.phone,
        "license_number": profile.license_number,
    }


def issue_token(user, profile):
    claims = _profile_payload(user, profile)
    return token_auth.issue_token(claims)


def verify_token(token):
    return token_auth.decode_token(token)


@csrf_exempt
@require_http_methods(["POST"])
def invite_farmer_view(request):
    """Create an invited farmer account (status='invited') without requiring a password yet.

    Used when a veterinarian creates an invited farmer in the Registry and links by user_id.
    """
    data = _json_body(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    full_name = (data.get("full_name") or "").strip()
    phone = (data.get("phone") or "").strip()
    wilaya = (data.get("wilaya") or "").strip()
    clinic_id = data.get("clinic_id")
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()

    if not full_name and not username:
        return JsonResponse({"error": "full_name or username is required."}, status=400)

    if not username:
        base_slug = "".join(ch.lower() for ch in full_name if ch.isalnum()) or "farmer"
        candidate = f"invited_{base_slug}"
        idx = 1
        while User.objects.filter(username=candidate).exists():
            idx += 1
            candidate = f"invited_{base_slug}_{idx}"
        username = candidate

    try:
        with transaction.atomic():
            user = User(username=username, email=email, is_active=False)
            user.set_unusable_password()
            user.save()
            profile = AccountProfile.objects.create(
                user=user,
                role=AccountProfile.Role.FARMER,
                status=AccountProfile.Status.INVITED,
                full_name=full_name,
                phone=phone,
                wilaya=wilaya,
                clinic_id=clinic_id if isinstance(clinic_id, int) else None,
            )
    except IntegrityError:
        return JsonResponse({"error": "username already exists."}, status=409)

    payload = _profile_payload(user, profile)
    amqp_client.publish_event(
        "notify.account.invited",
        {"summary": f"Farmer account invited: {username}", "account": payload},
    )
    return JsonResponse(payload, status=201)



@csrf_exempt
@require_http_methods(["POST"])
def register_view(request):
    """Submit an account registration request (status starts as 'pending', or transitions 'invited' -> 'pending')."""
    data = _json_body(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body."}, status=400)

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    raw_role = (data.get("role") or AccountProfile.Role.VETERINARIAN).strip()
    role = token_auth.normalize_role(raw_role)
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip()
    phone = (data.get("phone") or "").strip()
    wilaya = (data.get("wilaya") or "").strip()
    clinic_id = data.get("clinic_id")
    license_number = (data.get("license_number") or "").strip()
    invited_user_id = data.get("invited_user_id")

    if not username or not password:
        return JsonResponse({"error": "username and password are required."}, status=400)
    if len(password) < 6:
        return JsonResponse({"error": "password must be at least 6 characters."}, status=400)
    if role not in ("administrator", "veterinarian", "farmer"):
        return JsonResponse({"error": "role must be administrator, veterinarian, or farmer."}, status=400)

    # Support claiming an invited account by invited_user_id or existing invited username
    existing_invited = None
    if invited_user_id:
        existing_invited = User.objects.filter(pk=invited_user_id).select_related("account_profile").first()
    elif User.objects.filter(username=username, account_profile__status=AccountProfile.Status.INVITED).exists():
        existing_invited = User.objects.filter(username=username).select_related("account_profile").first()

    if existing_invited and getattr(existing_invited, "account_profile", None) and existing_invited.account_profile.status == AccountProfile.Status.INVITED:
        try:
            with transaction.atomic():
                existing_invited.username = username
                if email:
                    existing_invited.email = email
                existing_invited.set_password(password)
                existing_invited.is_active = False
                existing_invited.save()
                profile = existing_invited.account_profile
                profile.status = AccountProfile.Status.PENDING
                if full_name:
                    profile.full_name = full_name
                if phone:
                    profile.phone = phone
                if wilaya:
                    profile.wilaya = wilaya
                if isinstance(clinic_id, int):
                    profile.clinic_id = clinic_id
                profile.save()
        except IntegrityError:
            return JsonResponse({"error": "username already exists."}, status=409)
        return JsonResponse(_profile_payload(existing_invited, profile), status=201)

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

    payload = _profile_payload(user, profile)
    amqp_client.publish_event(
        "notify.account.invited",
        {"summary": f"Farmer account invited: {username}", "account": payload},
    )
    return JsonResponse(payload, status=201)



@csrf_exempt
@require_http_methods(["POST"])
def login_view(request):
    """Authenticate user, enforce active account status, and issue signed token with (user_id, role, clinic_id)."""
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
        role = AccountProfile.Role.ADMINISTRATOR if (user.is_superuser or user.is_staff) else AccountProfile.Role.VETERINARIAN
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
    token = token_auth.extract_bearer_token(request)
    if not token:
        return JsonResponse({"valid": False, "error": "Missing token."}, status=401)
    try:
        claims = verify_token(token)
    except signing.SignatureExpired:
        return JsonResponse({"valid": False, "error": "Token expired."}, status=401)
    except signing.BadSignature:
        return JsonResponse({"valid": False, "error": "Invalid token."}, status=401)

    user = User.objects.filter(pk=claims.get("user_id")).select_related("account_profile").first()
    if not user:
        return JsonResponse({"valid": False, "error": "User not found."}, status=401)
    profile = getattr(user, "account_profile", None)
    if profile and profile.status != AccountProfile.Status.ACTIVE:
        return JsonResponse(
            {"valid": False, "error": f"Account status is {profile.status}.", "status": profile.status},
            status=403,
        )
    if not user.is_active:
        return JsonResponse({"valid": False, "error": "Account inactive."}, status=403)

    return JsonResponse({"valid": True, "claims": _profile_payload(user, profile) if profile else claims})


@csrf_exempt
@require_http_methods(["POST"])
def status_update_view(request, user_id):
    """Approve, reject, suspend, or transition an account between statuses (invited, pending, active, suspended)."""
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
    if "clinic_id" in data and (isinstance(data["clinic_id"], int) or data["clinic_id"] is None):
        profile.clinic_id = data["clinic_id"]
    if "role" in data and data["role"]:
        norm_role = token_auth.normalize_role(data["role"])
        if norm_role in ("administrator", "veterinarian", "farmer"):
            profile.role = norm_role
    if "rejection_reason" in data:
        profile.rejection_reason = str(data.get("rejection_reason") or "")[:250]
    profile.save()

    payload = _profile_payload(user, profile)
    amqp_client.publish_event(
        "notify.account.status_updated",
        {"summary": f"Account {user.username} status -> {new_status}", "account": payload},
    )
    return JsonResponse(payload)



@require_http_methods(["GET"])
def account_detail_view(request, user_id):
    user = User.objects.filter(pk=user_id).select_related("account_profile").first()
    if not user or not getattr(user, "account_profile", None):
        return JsonResponse({"error": "User not found."}, status=404)
    return JsonResponse(_profile_payload(user, user.account_profile))


@require_http_methods(["GET"])
def accounts_list_view(request):
    """List accounts with optional status or role filter."""
    qs = AccountProfile.objects.select_related("user").all()
    raw_role = (request.GET.get("role") or "").strip()
    status_val = (request.GET.get("status") or "").strip().lower()
    if raw_role:
        qs = qs.filter(role=token_auth.normalize_role(raw_role))
    if status_val:
        qs = qs.filter(status=status_val)
    return JsonResponse({"accounts": [_profile_payload(p.user, p) for p in qs]})
