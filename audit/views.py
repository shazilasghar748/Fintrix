from rest_framework.generics import ListAPIView
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated

from accounts.permissions import IsInvestigatorOrAdmin
from .models import AuditEvent


class AuditEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = AuditEvent
        fields = ["id", "actor_username", "action", "target", "detail", "ip_address", "created_at"]
        read_only_fields = fields


class AuditListAPIView(ListAPIView):
    """GET /api/audit: read-only trail for investigators and administrators."""
    serializer_class = AuditEventSerializer
    permission_classes = [IsAuthenticated, IsInvestigatorOrAdmin]
    queryset = AuditEvent.objects.all()[:200]
