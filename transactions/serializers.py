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
        fields = ["id", "sender", "receiver", "sender_name", "receiver_name", "amount_paisa", "amount", "reference", "description", "status", "created_at"]
        read_only_fields = fields
    def get_amount(self, obj):
        return f"{obj.amount_paisa / 100:.2f} PKR"
