from decimal import Decimal

from rest_framework import serializers
from .models import Transaction


class TransactionSerializer(serializers.ModelSerializer):
    sender = serializers.CharField(source="sender_wallet.owner.username", read_only=True)
    receiver = serializers.CharField(source="receiver_wallet.owner.username", read_only=True)
    sender_name = serializers.CharField(source="sender_wallet.owner.display_name", read_only=True)
    receiver_name = serializers.CharField(source="receiver_wallet.owner.display_name", read_only=True)
    amount = serializers.SerializerMethodField()

    class Meta:
        model = Transaction
        # VULN-V5 (excessive data exposure): risk_score is an internal field and is returned to every caller
        # who can read the transaction. The secure version leaves it out of this serializer.
        fields = ["id", "sender", "receiver", "sender_name", "receiver_name", "amount_paisa", "amount",
                  "reference", "description", "status", "risk_score", "created_at"]
        read_only_fields = fields

    def get_amount(self, obj):
        return f"{obj.amount_paisa / 100:.2f} PKR"


class TransferRequestSerializer(serializers.Serializer):
    receiver_username = serializers.CharField(max_length=150)
    # The form sends rupees (amount_pkr). Clients that already send paisa (amount_paisa) still work.
    amount_paisa = serializers.IntegerField(required=False)
    amount_pkr = serializers.DecimalField(max_digits=14, decimal_places=2, required=False, min_value=Decimal("0.01"))
    description = serializers.CharField(max_length=240, required=False, allow_blank=True, default="")
    pin = serializers.CharField(max_length=12, required=False, allow_blank=True, write_only=True, default="")

    def validate(self, attrs):
        if attrs.get("amount_paisa") is None:
            if attrs.get("amount_pkr") is None:
                raise serializers.ValidationError({"amount_pkr": ["Enter an amount."]})
            attrs["amount_paisa"] = int((attrs.pop("amount_pkr") * 100).to_integral_value())
        attrs.pop("amount_pkr", None)
        return attrs
