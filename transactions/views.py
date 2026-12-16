from django.core.cache import cache
from django.db import OperationalError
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


PIN_MAX_FAILURES = 5          # wrong guesses allowed per window
PIN_LOCK_SECONDS = 15 * 60  # window length; the count resets when it expires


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
        qs = Transaction.objects.select_related("sender_wallet__owner", "receiver_wallet__owner")
        return _visible_transactions(self.request.user, qs)  # Hardened (V2): same visibility rule as the list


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
        # Hardened (V19): count wrong PIN attempts per customer. After PIN_MAX_FAILURES wrong guesses the
        # transfer endpoint refuses further PIN checks until the window expires. A correct PIN clears the count.
        fail_key = f"pin-fail:{request.user.pk}"
        if (cache.get(fail_key) or 0) >= PIN_MAX_FAILURES:
            return Response({"detail": "Too many incorrect PIN attempts. Try again later."}, status=429)
        if not request.user.check_transfer_pin(pin):
            cache.add(fail_key, 0, PIN_LOCK_SECONDS)
            try:
                cache.incr(fail_key)
            except ValueError:
                cache.set(fail_key, 1, PIN_LOCK_SECONDS)
            return Response({"detail": "Incorrect transfer PIN."}, status=status.HTTP_400_BAD_REQUEST)
        cache.delete(fail_key)
        sender = Wallet.objects.filter(owner=request.user, status=Wallet.Status.ACTIVE).first()
        receiver = Wallet.objects.filter(owner__username=data["receiver_username"]).first()
        if sender is None or receiver is None:
            return Response({"detail": "Sender or receiver wallet not found."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            tx = post_transfer(sender, receiver, data["amount_paisa"], data["description"])
        except TransferError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except OperationalError:
            # Hardened (V11): SQLite reports a locked database when transfers collide. Nothing was committed,
            # so the client is told to retry instead of receiving a server error.
            return Response({"detail": "Another transfer is being processed. Please try again."}, status=status.HTTP_409_CONFLICT)
        record(request.user, "transfer.create", tx.reference, f"{tx.amount_paisa} paisa to {receiver.owner.username}", request)
        return Response(TransactionSerializer(tx).data, status=status.HTTP_201_CREATED)


class TransactionSearchAPIView(APIView):
    """GET /api/transactions/search?q=...: search by reference or note."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        term = request.query_params.get("q", "")[:100]
        # Hardened (V6): the ORM builds a parameterised query, and the list endpoint's visibility rule applies.
        qs = _visible_transactions(request.user, Transaction.objects.all())
        qs = qs.filter(Q(description__icontains=term) | Q(reference__icontains=term)).order_by("-created_at")[:50]
        rows = list(qs.values("id", "reference", "description", "amount_paisa", "status", "created_at"))
        return Response({"count": len(rows), "results": rows})
