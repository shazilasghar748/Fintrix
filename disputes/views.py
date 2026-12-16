from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsCustomer, IsInvestigatorOrAdmin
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
    # VULN-V3 (BFLA): only "is logged in" is checked, so any signed-in user can approve a refund.
    # VULN-V4 (workflow bypass): the dispute is not required to be RECOMMENDED, and the requester is not
    # prevented from approving their own dispute.
    # VULN-V12 (refund abuse): the amount is taken from the request, is not capped at the original transfer,
    # and a dispute can be approved again. The secure version uses IsAdminRole, requires RECOMMENDED,
    # rejects self-approval, and caps the refund at min(requested, transfer amount) once.
    permission_classes = [IsAuthenticated]

    def post(self, request, id):
        dispute = get_object_or_404(Dispute.objects.select_related("transaction__sender_wallet", "transaction__receiver_wallet"), id=id)
        amount = int(request.data.get("amount_paisa") or dispute.requested_amount_paisa)
        post_refund(dispute, amount)  # VULN-V12: no cap, no repeat check (see disputes/services.py)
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
        return Response(DisputeSerializer(dispute).data)
