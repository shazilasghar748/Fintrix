from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from audit.services import record
from .models import RiskLimit

LIMIT_FIELDS = ["high_amount_paisa", "velocity_count", "velocity_window_minutes", "new_recipient_paisa"]
# Hardened (V16): safe ranges. A rule can be tightened or loosened, but not switched off (no zero, no negative).
LIMIT_RANGES = {
    "high_amount_paisa": (1000, 10000000),       # PKR 10 to PKR 100,000
    "velocity_count": (1, 50),
    "velocity_window_minutes": (1, 1440),
    "new_recipient_paisa": (1000, 10000000),
}


def _limits_payload(limits):
    return {field: getattr(limits, field) for field in LIMIT_FIELDS} | {"updated_at": limits.updated_at}


class RiskLimitAPIView(APIView):
    """GET and PATCH /api/admin/limits: administrators read and change the fraud-rule thresholds."""
    permission_classes = [IsAuthenticated, IsAdminRole]

    def get(self, request):
        return Response(_limits_payload(RiskLimit.current()))

    def patch(self, request):
        limits = RiskLimit.current()
        changed = []
        for field in LIMIT_FIELDS:
            if field in request.data:
                # VULN-V16 (unvalidated risk configuration): the value is taken as entered. Zero, negative and
                # very large amounts are accepted, so a single edit can switch a rule off, and no second approver
                # is needed. The secure version checks each value against a range and requires dual approval.
                try:
                    value = int(request.data[field])
                except (TypeError, ValueError):
                    return Response({"detail": f"{field} must be a whole number."}, status=status.HTTP_400_BAD_REQUEST)
                low, high = LIMIT_RANGES[field]  # Hardened (V16): every rule must stay inside its safe range
                if not low <= value <= high:
                    return Response({"detail": f"{field} must be between {low} and {high}."}, status=status.HTTP_400_BAD_REQUEST)
                setattr(limits, field, value)
                changed.append(f"{field}={value}")
        if not changed:
            return Response({"detail": "No limit fields were supplied."}, status=status.HTTP_400_BAD_REQUEST)
        limits.save()
        record(request.user, "limits.update", "risk rules", ", ".join(changed), request)
        return Response(_limits_payload(limits))
