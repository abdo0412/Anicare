from django.core.exceptions import PermissionDenied

from .models import OperationLog
from .vetapi import VetAPIError, VetAPIUnavailable


def execute(user, kind, key, summary, func):
    """Run one Vet API write exactly once per submission key.

    Returns (state, payload):  ok | already | in_progress | failed (VetAPIError) | unknown (outage)
    """
    log, created = OperationLog.objects.get_or_create(key=key, defaults={"kind": kind, "user": user, "summary": summary[:250]})
    if log.user_id != user.pk or log.kind != kind:
        raise PermissionDenied
    if log.status == OperationLog.SUCCEEDED:
        return "already", log
    if not created and log.is_recent_pending:
        return "in_progress", log
    try:
        result = func()
    except VetAPIError as exc:
        log.mark(OperationLog.FAILED, detail=f"{exc.status} {exc.code}")
        return "failed", exc
    except VetAPIUnavailable as exc:
        log.mark(OperationLog.UNKNOWN, detail=str(exc))
        return "unknown", exc
    log.mark(OperationLog.SUCCEEDED, ref=result.get("id") or result.get("batch", {}).get("id", ""))
    return "ok", result
