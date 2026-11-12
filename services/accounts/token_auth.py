"""Shared token authentication utility."""
import os
from functools import wraps

from django.conf import settings
from django.core import signing
from django.http import JsonResponse

TOKEN_SALT = "anicar.shared.token.v1"

ROLE_ALIASES = {
    "ADMIN": "administrator",
    "ADMINISTRATOR": "administrator",
    "administrator": "administrator",
    "VET": "veterinarian",
    "VETERINARIAN": "veterinarian",
    "veterinarian": "veterinarian",
    "FARMER": "farmer",
    "farmer": "farmer",
}


def normalize_role(role):
    if not role:
        return ""
    return ROLE_ALIASES.get(str(role).strip(), str(role).strip().lower())


def get_token_secret():
    return (
        getattr(settings, "TOKEN_SECRET", None)
        or os.environ.get("TOKEN_SECRET")
        or "anicar-shared-token-secret-2026"
    )


def issue_token(claims):
    payload = dict(claims)
    payload["role"] = normalize_role(payload.get("role", "veterinarian"))
    return signing.dumps(payload, key=get_token_secret(), salt=TOKEN_SALT)


def decode_token(token, max_age=86400 * 7):
    data = signing.loads(token, key=get_token_secret(), salt=TOKEN_SALT, max_age=max_age)
    data["role"] = normalize_role(data.get("role"))
    return data


def extract_bearer_token(request):
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip()
    if request.headers.get("X-Anicar-Token"):
        return request.headers["X-Anicar-Token"].strip()
    return (request.GET.get("token") or "").strip()


def verify_request_token(request, allowed_roles=None):
    """Validate the request's Bearer token.

    Returns (claims, None) on success, or (None, JsonResponse) on failure.
    """
    token = extract_bearer_token(request)
    if not token:
        return None, JsonResponse({"error": "Authentication token required."}, status=401)
    try:
        claims = decode_token(token)
    except signing.SignatureExpired:
        return None, JsonResponse({"error": "Token expired."}, status=401)
    except signing.BadSignature:
        return None, JsonResponse({"error": "Invalid authentication token."}, status=401)

    status_val = (claims.get("status") or "").lower()
    if status_val != "active":
        return None, JsonResponse(
            {"error": f"Account is not active (status: {status_val}).", "status": status_val},
            status=403,
        )

    role = normalize_role(claims.get("role"))
    if allowed_roles:
        normalized_allowed = {normalize_role(r) for r in allowed_roles}
        if role not in normalized_allowed:
            return None, JsonResponse(
                {"error": "Insufficient role permissions.", "required_roles": sorted(normalized_allowed)},
                status=403,
            )

    request.token_claims = claims
    return claims, None


def require_token(roles=None):
    """View decorator enforcing a valid, active shared token and optional role check."""
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            claims, error_response = verify_request_token(request, allowed_roles=roles)
            if error_response is not None:
                return error_response
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator
