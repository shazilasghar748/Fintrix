from rest_framework import serializers
from .models import Alert
class AlertSerializer(serializers.ModelSerializer):
    transaction_reference = serializers.CharField(source="transaction.reference", read_only=True)
    class Meta:
        model = Alert
        fields = ["id", "transaction", "transaction_reference", "title", "details", "severity", "is_resolved", "created_at"]
        read_only_fields = fields
