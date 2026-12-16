from django.shortcuts import get_object_or_404
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole, IsCustomer
from audit.services import record
from .models import Wallet
from .serializers import WalletSerializer


class MyWalletsAPIView(ListAPIView):
    serializer_class = WalletSerializer
    permission_classes = [IsAuthenticated, IsCustomer]

    def get_queryset(self):
        return Wallet.objects.filter(owner=self.request.user).order_by("-created_at")


class WalletDetailAPIView(RetrieveAPIView):
    serializer_class = WalletSerializer
    permission_classes = [IsAuthenticated, IsCustomer]
    lookup_field = "id"

    def get_queryset(self):
        # VULN-V2 (BOLA / IDOR): the queryset is not restricted to the owner, so any customer can read
        # any wallet by UUID. The secure version returns Wallet.objects.filter(owner=self.request.user).
        return Wallet.objects.filter(owner=self.request.user)


class WalletFreezeAPIView(APIView):
    """POST /api/admin/wallets/{id}/freeze: freeze, unfreeze or close a wallet."""
    # VULN-V3 (BFLA): only "is logged in" is checked. Any signed-in user, including a customer or an
    # investigator, can change any wallet's status. The secure version uses IsAdminRole.
    permission_classes = [IsAuthenticated, IsAdminRole]  # Hardened (V3): administrators only

    def post(self, request, id):
        wallet = get_object_or_404(Wallet, id=id)
        new_status = request.data.get("status", Wallet.Status.FROZEN)
        if new_status not in Wallet.Status.values:
            return Response({"detail": "status must be ACTIVE, FROZEN or CLOSED."}, status=400)
        wallet.status = new_status
        wallet.save(update_fields=["status"])
        record(request.user, "wallet.status", str(wallet.id), new_status, request)
        return Response(WalletSerializer(wallet).data)
