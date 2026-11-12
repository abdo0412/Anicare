"""Shared token authentication utility."""
import os
from functools import wraps

from django.conf import settings
from django.core import signing
from django.http import JsonResponse

TOKEN_SALT = "anicar.shared.token.v1"
LEGACY_TOKEN_SALT = "anicar.accounts.token.v1"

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
    try:
        data = signing.loads(token, key=get_token_secret(), salt=TOKEN_SALT, max_age=max_age)
    except signing.BadSignature:
        data = signing.loads(token, salt=LEGACY_TOKEN_SALT, max_age=max_age)
    data["role"] = normalize_role(data.get("role"))
    return data
