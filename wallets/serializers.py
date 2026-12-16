from rest_framework import serializers
from .models import Wallet
class WalletSerializer(serializers.ModelSerializer):
    balance = serializers.SerializerMethodField()
    owner_username = serializers.CharField(source="owner.username", read_only=True)
    class Meta:
        model = Wallet
        fields = ["id", "owner_username", "balance_paisa", "balance", "currency", "status", "created_at"]
        read_only_fields = fields
    def get_balance(self, obj):
        return f"{obj.balance_paisa / 100:.2f} {obj.currency}"
