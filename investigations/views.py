from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from accounts.permissions import IsInvestigator
from .models import Alert
from .serializers import AlertSerializer

class AlertListAPIView(ListAPIView):
    serializer_class = AlertSerializer
    permission_classes = [IsAuthenticated, IsInvestigator]
    queryset = Alert.objects.select_related("transaction").order_by("-created_at")
