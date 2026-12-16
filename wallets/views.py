from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from accounts.permissions import IsCustomer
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
        # Restrict the queryset itself: foreign wallet IDs are never retrievable.
        return Wallet.objects.filter(owner=self.request.user)
