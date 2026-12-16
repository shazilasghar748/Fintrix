from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from .models import Transaction
from .serializers import TransactionSerializer
from accounts.models import User
from accounts.permissions import IsCustomer

class TransactionListAPIView(ListAPIView):
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]
    def get_queryset(self):
        user = self.request.user
        qs = Transaction.objects.select_related("sender_wallet__owner", "receiver_wallet__owner")
        if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.INVESTIGATOR):
            return qs
        return qs.filter(Q(sender_wallet__owner=user) | Q(receiver_wallet__owner=user))

class TransactionDetailAPIView(RetrieveAPIView):
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "id"
    def get_queryset(self):
        user = self.request.user
        qs = Transaction.objects.select_related("sender_wallet__owner", "receiver_wallet__owner")
        if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.INVESTIGATOR):
            return qs
        return qs.filter(Q(sender_wallet__owner=user) | Q(receiver_wallet__owner=user))
