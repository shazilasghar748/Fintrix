from django.db import transaction as db_transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdminRole, IsCustomer, IsInvestigatorOrAdmin
from audit.services import record
from transactions.models import Transaction
from .models import Dispute
from .services import post_refund


class DisputeSerializer(serializers.ModelSerializer):
    transaction_reference = serializers.CharField(source="transaction.reference", read_only=True)
    requester_username = serializers.CharField(source="requester.username", read_only=True)

    class Meta:
        model = Dispute
        fields = ["id", "transaction", "transaction_reference", "requester_username", "reason",
                  "requested_amount_paisa", "status", "recommendation", "recommendation_note",
                  "refunded_amount_paisa", "created_at"]
        read_only_fields = fields


class DisputeCreateAPIView(APIView):
    """POST /api/disputes: a customer disputes a transfer they sent."""
    permission_classes = [IsAuthenticated, IsCustomer]

    def post(self, request):
        tx = get_object_or_404(Transaction.objects.select_related("sender_wallet__owner"),
                               id=request.data.get("transaction_id"))
        if tx.sender_wallet.owner_id != request.user.id:
            return Response({"detail": "You can only dispute a transfer you sent."}, status=400)
        amount = int(request.data.get("requested_amount_paisa") or tx.amount_paisa)
        dispute = Dispute.objects.create(transaction=tx, requester=request.user,
                                         reason=str(request.data.get("reason", ""))[:2000],
                                         requested_amount_paisa=amount)
        record(request.user, "dispute.open", tx.reference, f"dispute {dispute.id}", request)
        return Response(DisputeSerializer(dispute).data, status=status.HTTP_201_CREATED)


class DisputeRecommendAPIView(APIView):
    """POST /api/disputes/{id}/recommend: an investigator (or administrator) recommends an outcome."""
    permission_classes = [IsAuthenticated, IsInvestigatorOrAdmin]

    def post(self, request, id):
        dispute = get_object_or_404(Dispute.objects.select_related("transaction"), id=id)
        if dispute.status != Dispute.Status.OPEN:
            return Response({"detail": "Only an OPEN dispute can be recommended."}, status=400)
        recommendation = request.data.get("recommendation")
        if recommendation not in Dispute.Recommendation.values:
            return Response({"detail": "recommendation must be REFUND or REJECT."}, status=400)
        dispute.recommendation = recommendation
        dispute.recommendation_note = str(request.data.get("note", ""))[:240]
        dispute.recommended_by = request.user
        dispute.status = Dispute.Status.RECOMMENDED
        dispute.save()
        record(request.user, "dispute.recommend", dispute.transaction.reference, recommendation, request)
        return Response(DisputeSerializer(dispute).data)


class DisputeApproveAPIView(APIView):
    """POST /api/disputes/{id}/approve: an administrator approves a refund and posts it to the ledger."""
    # Hardened (V3, V4, V12):
    #  - only administrators may approve (IsAdminRole);
    #  - the dispute must be RECOMMENDED for a REFUND;
    #  - the requester and the person who recommended the refund cannot approve it (separation of duties);
    #  - the amount is capped at the lower of the customer's request and the unrefunded transfer amount;
    #  - the row is locked and re-checked, so a second approval fails once the first has committed.
    permission_classes = [IsAuthenticated, IsAdminRole]

    def post(self, request, id):
        try:
            requested_override = int(request.data.get("amount_paisa") or 0)
        except (TypeError, ValueError):
            return Response({"detail": "amount_paisa must be a whole number of paisa."}, status=400)
        with db_transaction.atomic():
            dispute = get_object_or_404(
                Dispute.objects.select_for_update().select_related("transaction__sender_wallet", "transaction__receiver_wallet"),
                id=id)
            if dispute.status != Dispute.Status.RECOMMENDED or dispute.recommendation != Dispute.Recommendation.REFUND:
                return Response({"detail": "Only a RECOMMENDED refund can be approved."}, status=400)
            if request.user.id in (dispute.requester_id, dispute.recommended_by_id):
                return Response({"detail": "The requester and the recommender cannot approve this dispute."}, status=403)
            amount = requested_override or dispute.requested_amount_paisa
            unrefunded = dispute.transaction.amount_paisa - (dispute.refunded_amount_paisa or 0)
            if amount <= 0 or amount > dispute.requested_amount_paisa or amount > unrefunded:
                return Response({"detail": f"Refund must be between 1 and {min(dispute.requested_amount_paisa, unrefunded)} paisa."}, status=400)
            post_refund(dispute, amount)
            dispute.status = Dispute.Status.APPROVED
            dispute.decided_by = request.user
            dispute.save(update_fields=["status", "decided_by"])
        record(request.user, "dispute.approve", dispute.transaction.reference, f"refund {amount} paisa", request)
        return Response(DisputeSerializer(dispute).data)

class DisputeReadAPIView(APIView):
    """GET /api/disputes/{id}: read one dispute (requester, investigators and administrators)."""
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        dispute = get_object_or_404(Dispute.objects.select_related("transaction", "requester"), id=id)
        # Hardened (broken object-level authorization, found in the audit): only the requester, an investigator
        # or an administrator may read a dispute. Anyone else gets 404, the same answer as for a missing id.
        staff = request.user.is_superuser or request.user.role in (User.Role.INVESTIGATOR, User.Role.ADMIN)
        if dispute.requester_id != request.user.id and not staff:
            return Response({"detail": "Not found."}, status=404)
        return Response(DisputeSerializer(dispute).data)
