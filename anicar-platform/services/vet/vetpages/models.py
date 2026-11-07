from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class OperationLog(models.Model):
    PENDING = "pending"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    UNKNOWN = "unknown"

    STATUS_CHOICES = [
        (PENDING, "Pending"),
        (SUCCEEDED, "Succeeded"),
        (FAILED, "Failed"),
        (UNKNOWN, "Unknown"),
    ]

    key = models.UUIDField(unique=True)
    kind = models.CharField(max_length=40)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="operation_logs")
    summary = models.CharField(max_length=250, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=PENDING)
    remote_ref = models.CharField(max_length=64, blank=True, default="")
    detail = models.CharField(max_length=250, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_recent_pending(self):
        return self.status == self.PENDING and (timezone.now() - self.updated_at) < timedelta(seconds=30)

    def mark(self, status, ref="", detail=""):
        self.status = status
        if ref != "":
            self.remote_ref = str(ref)[:64]
        if detail != "":
            self.detail = str(detail)[:250]
        self.save(update_fields=["status", "remote_ref", "detail", "updated_at"])
