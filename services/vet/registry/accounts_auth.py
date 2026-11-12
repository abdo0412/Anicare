"""Accounts<->Vet Authentication Bridge.

Allows the Vet service to:
1. Authenticate login credentials against the Accounts microservice (via Consul discovery or ACCOUNTS_SERVICE_URL),
   with transparent fallback to local Django User credentials when running standalone.
2. Verify signed Bearer tokens issued by the Accounts microservice (`Authorization: Bearer <token>`)
   and automatically materialize/sync the corresponding local Django User, VetProfile, or Farmer profile.
"""
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.core import signing
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed

import consul_client
import token_auth
from .models import Clinic, Farmer, VetProfile


def _accounts_base_url():
    explicit = getattr(settings, "ACCOUNTS_SERVICE_URL", "")
    if explicit:
        return explicit.rstrip("/")
    try:
        found = consul_client.discover("accounts")
        if found:
            address, port = found
            return f"http://{address}:{port}"
    except Exception:
        pass
    return None


def issue_local_accounts_token(user):
    """Issue a signed token compatible with the Accounts service token format."""
    role = "veterinarian"
    clinic_id = None
    wilaya = ""
    if user.is_superuser or user.is_staff:
        role = "administrator"
    elif hasattr(user, "vet_profile") and user.vet_profile:
        role = "veterinarian"
        clinic_id = user.vet_profile.clinic_id
        wilaya = user.vet_profile.clinic.wilaya
    elif hasattr(user, "farmer_profile") and user.farmer_profile:
        role = "farmer"
        clinic_id = user.farmer_profile.clinic_id
        wilaya = user.farmer_profile.wilaya

    claims = {
        "user_id": user.pk,
        "username": user.username,
        "email": user.email,
        "full_name": user.get_full_name() or user.username,
        "role": role,
        "status": "active" if user.is_active else "suspended",
        "clinic_id": clinic_id,
        "wilaya": wilaya,
    }
    return token_auth.issue_token(claims)


def verify_accounts_token(token):
    """Verify a token via Accounts service `/verify` if reachable, or cryptographically via shared signing."""
    base = _accounts_base_url()
    if base:
        req = urllib.request.Request(
            f"{base}/verify",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=2) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("valid") and data.get("claims"):
                    return data["claims"]
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                return None
        except Exception:
            pass

    try:
        claims = token_auth.decode_token(token)
        if claims.get("status") != "active":
            return None
        return claims
    except signing.BadSignature:
        return None


def materialize_user_from_claims(claims):
    """Ensure local User and role profile (administrator, veterinarian, farmer) match verified Accounts claims."""
    User = get_user_model()
    username = (claims.get("username") or "").strip()
    if not username:
        return None

    full_name = (claims.get("full_name") or "").strip()
    parts = full_name.split(" ", 1) if full_name else ["", ""]
    first_name = parts[0]
    last_name = parts[1] if len(parts) > 1 else ""
    role = token_auth.normalize_role(claims.get("role") or "veterinarian")
    is_active = (claims.get("status") or "active") == "active"
    accounts_uid = claims.get("user_id")

    user, _created = User.objects.get_or_create(
        username=username,
        defaults={
            "email": claims.get("email") or "",
            "first_name": first_name,
            "last_name": last_name,
            "is_active": is_active,
            "is_staff": role == "administrator",
            "is_superuser": role == "administrator",
        },
    )
    if user.is_active != is_active:
        user.is_active = is_active
        user.save(update_fields=["is_active"])
    if not user.is_active:
        return None

    clinic_id = claims.get("clinic_id")
    clinic = Clinic.objects.filter(pk=clinic_id).first() if clinic_id else Clinic.objects.first()
    if not clinic and role in ("veterinarian", "farmer"):
        clinic = Clinic.objects.create(name="Clinique Centrale", wilaya=claims.get("wilaya") or "Alger")

    if role == "veterinarian" and clinic and not hasattr(user, "vet_profile"):
        VetProfile.objects.get_or_create(
            user=user,
            defaults={"clinic": clinic, "license_number": claims.get("license_number") or ""},
        )
    elif role == "farmer" and clinic:
        # Check if an invited farmer already has this accounts_user_id
        invited_farmer = None
        if isinstance(accounts_uid, int):
            invited_farmer = Farmer.objects.filter(accounts_user_id=accounts_uid).first()
        if invited_farmer and not invited_farmer.user_id:
            invited_farmer.user = user
            invited_farmer.save(update_fields=["user"])
        elif not hasattr(user, "farmer_profile"):
            Farmer.objects.get_or_create(
                user=user,
                defaults={
                    "accounts_user_id": accounts_uid if isinstance(accounts_uid, int) else None,
                    "full_name": full_name or username,
                    "phone": claims.get("phone") or "0550000000",
                    "email": claims.get("email") or "",
                    "wilaya": claims.get("wilaya") or clinic.wilaya or "Alger",
                    "clinic": clinic,
                },
            )
    return user


class AccountsServiceBackend(ModelBackend):
    """Authenticate against services/accounts when reachable, with transparent local fallback."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        base = _accounts_base_url()
        if base:
            body = json.dumps({"username": username, "password": password}).encode("utf-8")
            req = urllib.request.Request(
                f"{base}/login",
                data=body,
                headers={"Content-Type": "application/json", "Accept": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=2) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                    claims = payload.get("user") or {}
                    user = materialize_user_from_claims(claims)
                    if user and request is not None and hasattr(request, "session"):
                        request.session["accounts_token"] = payload.get("token", "")
                    if user:
                        return user
            except urllib.error.HTTPError:
                pass
            except Exception:
                pass

        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user and request is not None and hasattr(request, "session"):
            request.session["accounts_token"] = issue_local_accounts_token(user)
        return user


class AccountsTokenAuthentication(BaseAuthentication):
    """DRF Authentication class accepting Bearer tokens issued by services/accounts."""

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return None
        token = header[7:].strip()
        if not token:
            return None
        expected_service_token = getattr(settings, "REGISTRY_SERVICE_TOKEN", "")
        if expected_service_token and token == expected_service_token:
            return None

        claims = verify_accounts_token(token)
        if not claims:
            raise AuthenticationFailed("Invalid or expired Accounts bearer token.")
        user = materialize_user_from_claims(claims)
        if not user:
            raise AuthenticationFailed("User account is not active.")
        return (user, token)
