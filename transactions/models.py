import secrets
import uuid

from django.conf import settings
from django.db import models
from wallets.models import Wallet


def new_reference():
    return "FTX-" + secrets.token_hex(5).upper()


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
    # Internal risk score from the transfer engine. Never meant for customers (see VULN-V5 in the serializer).
    risk_score = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.reference


class LedgerEntry(models.Model):
    """One leg of a double-entry posting. Every transfer writes a DEBIT and a CREDIT leg of equal amount."""

    class Direction(models.TextChoices):
        DEBIT = "DEBIT", "Debit"
        CREDIT = "CREDIT", "Credit"

    class Kind(models.TextChoices):
        OPENING = "OPENING", "Opening balance"
        TRANSFER = "TRANSFER", "Transfer"
        REFUND = "REFUND", "Refund"

    id = models.BigAutoField(primary_key=True)
    wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="ledger_entries")
    transaction = models.ForeignKey(Transaction, on_delete=models.PROTECT, null=True, blank=True,
                                    related_name="ledger_entries")
    reference = models.CharField(max_length=60)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    direction = models.CharField(max_length=6, choices=Direction.choices)
    amount_paisa = models.PositiveBigIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.reference} {self.direction} {self.amount_paisa}"


class RiskLimit(models.Model):
    """The thresholds the transfer engine uses for its three risk rules. One row, edited by administrators."""

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    high_amount_paisa = models.BigIntegerField(default=200_000)
    velocity_count = models.PositiveIntegerField(default=5)
    velocity_window_minutes = models.PositiveIntegerField(default=10)
    new_recipient_paisa = models.BigIntegerField(default=50_000)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={
            "high_amount_paisa": settings.RISK_HIGH_AMOUNT_PAISA,
            "velocity_count": settings.RISK_VELOCITY_COUNT,
            "velocity_window_minutes": settings.RISK_VELOCITY_WINDOW_MINUTES,
            "new_recipient_paisa": settings.RISK_NEW_RECIPIENT_PAISA,
        })
        return obj
