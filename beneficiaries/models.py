from django.conf import settings
from django.db import models


class Beneficiary(models.Model):
    """A saved payee. Each customer keeps their own list, which is used to send money faster."""
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="beneficiaries")
    name = models.CharField(max_length=80)
    recipient_username = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return f"{self.name} ({self.recipient_username})"
