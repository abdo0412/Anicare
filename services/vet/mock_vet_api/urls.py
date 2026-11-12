import json
from django.http import JsonResponse
from django.urls import re_path
from django.views.decorators.csrf import csrf_exempt

from . import ledger


@csrf_exempt
def api_entry(request, subpath=""):
    body = None
    if request.body:
        try:
            body = json.loads(request.body)
        except ValueError:
            return JsonResponse({"error": "invalid_json"}, status=400)
    headers = {"Idempotency-Key": request.headers.get("Idempotency-Key", "")}
    status, payload = ledger.dispatch(
        request.method,
        subpath,
        params=request.GET.dict(),
        body=body,
        headers=headers,
    )
    return JsonResponse(payload, status=status)


urlpatterns = [
    re_path(r"^(?P<subpath>.*)$", api_entry),
]
