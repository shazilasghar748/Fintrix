from django.shortcuts import get_object_or_404
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsInvestigator
from audit.services import record
from .models import Alert
from .serializers import AlertSerializer


class AlertListAPIView(ListAPIView):
    serializer_class = AlertSerializer
    permission_classes = [IsAuthenticated, IsInvestigator]
    queryset = Alert.objects.select_related("transaction").order_by("-created_at")


class AlertResolveAPIView(APIView):
    """POST /api/alerts/{id}/resolve: close a risk alert."""
    # VULN-V3 (BFLA): only "is logged in" is checked. A customer can resolve an alert that the
    # investigator should review. The secure version uses IsInvestigator.
    permission_classes = [IsAuthenticated, IsInvestigator]  # Hardened (V3)

    def post(self, request, id):
        alert = get_object_or_404(Alert.objects.select_related("transaction"), id=id)
        alert.is_resolved = True
        alert.save(update_fields=["is_resolved"])
        record(request.user, "alert.resolve", alert.transaction.reference, alert.title, request)
        return Response(AlertSerializer(alert).data)
