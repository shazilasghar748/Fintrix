import uuid
from django.db import models
from wallets.models import Wallet

class Transaction(models.Model):
    class Status(models.TextChoices):
        COMPLETED = "COMPLETED", "Completed"
        PENDING = "PENDING", "Pending"
        FLAGGED = "FLAGGED", "Flagged"
        FAILED = "FAILED", "Failed"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender_wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="sent_transactions")
    receiver_wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="received_transactions")
    amount_paisa = models.PositiveBigIntegerField()
    reference = models.CharField(max_length=40, unique=True)
    description = models.CharField(max_length=240, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COMPLETED)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
    def __str__(self):
        return self.reference
