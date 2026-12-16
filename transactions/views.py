from django.db import connection
from django.db.models import Q
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCustomer
from audit.services import record
from wallets.models import Wallet
from .models import Transaction
from .serializers import TransactionSerializer, TransferRequestSerializer
from .services import TransferError, post_transfer


def _visible_transactions(user, queryset):
    """Customers see only transactions they took part in. Investigators and administrators see all."""
    if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.INVESTIGATOR):
        return queryset
    return queryset.filter(Q(sender_wallet__owner=user) | Q(receiver_wallet__owner=user))


class TransactionListAPIView(ListAPIView):
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = Transaction.objects.select_related("sender_wallet__owner", "receiver_wallet__owner")
        return _visible_transactions(self.request.user, qs)


class TransactionDetailAPIView(RetrieveAPIView):
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "id"

    def get_queryset(self):
        # VULN-V2 (BOLA / IDOR): the visibility rule from the list endpoint is not applied to the detail
        # endpoint, so any signed-in user can read any transaction by UUID.
        return Transaction.objects.select_related("sender_wallet__owner", "receiver_wallet__owner")


class TransferAPIView(APIView):
    """POST /api/transfers: send money from the signed-in customer's wallet to another customer.

    The request must carry the sender's transfer PIN. A forged cross-site request has no way to supply it.
    """
    permission_classes = [IsAuthenticated, IsCustomer]

    def post(self, request):
        serializer = TransferRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        pin = data.get("pin", "")
        if not request.user.transfer_pin:
            return Response({"detail": "No transfer PIN is set for this account."}, status=status.HTTP_400_BAD_REQUEST)
        if not pin:
            return Response({"detail": "Enter your transfer PIN."}, status=status.HTTP_400_BAD_REQUEST)
        if not request.user.check_transfer_pin(pin):
            return Response({"detail": "Incorrect transfer PIN."}, status=status.HTTP_400_BAD_REQUEST)
        sender = Wallet.objects.filter(owner=request.user, status=Wallet.Status.ACTIVE).first()
        receiver = Wallet.objects.filter(owner__username=data["receiver_username"]).first()
        if sender is None or receiver is None:
            return Response({"detail": "Sender or receiver wallet not found."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            tx = post_transfer(sender, receiver, data["amount_paisa"], data["description"])
        except TransferError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        record(request.user, "transfer.create", tx.reference, f"{tx.amount_paisa} paisa to {receiver.owner.username}", request)
        return Response(TransactionSerializer(tx).data, status=status.HTTP_201_CREATED)


class TransactionSearchAPIView(APIView):
    """GET /api/transactions/search?q=...: search by reference or note."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        term = request.query_params.get("q", "")
        # VULN-V6 (SQL injection): the search term is concatenated into the SQL text. The secure version
        # uses a parameterised query (or the ORM) and applies the same visibility rule as the list endpoint.
        sql = ("SELECT id, reference, description, amount_paisa, status, risk_score, created_at "
               "FROM transactions_transaction "
               f"WHERE description LIKE '%{term}%' OR reference LIKE '%{term}%' "
               "ORDER BY created_at DESC LIMIT 50")
        with connection.cursor() as cursor:
            cursor.execute(sql)
            columns = [col[0] for col in cursor.description]
            rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return Response({"count": len(rows), "results": rows})
