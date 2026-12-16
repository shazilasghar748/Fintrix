from django.conf import settings
from django.db import models
from transactions.models import Transaction


class Dispute(models.Model):
    """A customer's refund request on a transfer they sent.

    Workflow: OPEN -> RECOMMENDED (investigator) -> APPROVED or REJECTED (administrator).
    """

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        RECOMMENDED = "RECOMMENDED", "Recommended"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    class Recommendation(models.TextChoices):
        REFUND = "REFUND", "Refund"
        REJECT = "REJECT", "Reject"

    transaction = models.ForeignKey(Transaction, on_delete=models.PROTECT, related_name="disputes")
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="disputes")
    reason = models.TextField(blank=True)
    requested_amount_paisa = models.PositiveBigIntegerField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    recommendation = models.CharField(max_length=10, choices=Recommendation.choices, blank=True)
    recommendation_note = models.CharField(max_length=240, blank=True)
    recommended_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name="recommended_disputes")
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="decided_disputes")
    refunded_amount_paisa = models.PositiveBigIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Dispute {self.id} on {self.transaction.reference}"
