from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from .models import User
from .serializers import UserSummarySerializer
from .permissions import IsAdminRole

class AdminUsersAPIView(ListAPIView):
    serializer_class = UserSummarySerializer
    permission_classes = [IsAuthenticated, IsAdminRole]
    queryset = User.objects.all().order_by("id")
