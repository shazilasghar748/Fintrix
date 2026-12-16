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
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="created_alerts")
    def __str__(self):
        return self.title
