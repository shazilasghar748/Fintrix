from django.conf import settings
from django.db import models
from transactions.models import Transaction


class Alert(models.Model):
    class Severity(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    transaction = models.ForeignKey(Transaction, on_delete=models.PROTECT, related_name="alerts")
    title = models.CharField(max_length=120)
    details = models.TextField()
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MEDIUM)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="created_alerts")

    def __str__(self):
        return self.title


class Report(models.Model):
    """A review report written by an investigator and sent to the administrators.

    The counts are a snapshot taken when the report is sent, so later changes do not alter it.
    """
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reports")
    title = models.CharField(max_length=120)
    notes = models.TextField(blank=True)
    open_alerts = models.PositiveIntegerField(default=0)
    high_alerts = models.PositiveIntegerField(default=0)
    open_disputes = models.PositiveIntegerField(default=0)
    pending_documents = models.PositiveIntegerField(default=0)
    flagged_transfers = models.PositiveIntegerField(default=0)
    # The items behind the counts (alerts, flagged transfers, disputes, documents), recorded when the report is sent.
    snapshot = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
