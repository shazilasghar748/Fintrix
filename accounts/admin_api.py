from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import record
from .models import User
from .permissions import IsAdminRole
from .serializers import UserSummarySerializer


class AdminUsersAPIView(ListAPIView):
    serializer_class = UserSummarySerializer
    permission_classes = [IsAuthenticated, IsAdminRole]
    queryset = User.objects.all().order_by("id")


class AdminUserUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=User.Role.choices, required=False)
    is_active = serializers.BooleanField(required=False)


class AdminUserDetailAPIView(APIView):
    """PATCH /api/admin/users/{id}: change a role or deactivate an account (administrator only)."""
    permission_classes = [IsAuthenticated, IsAdminRole]

    def patch(self, request, id):
        target = get_object_or_404(User, id=id)
        serializer = AdminUserUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        for field, value in serializer.validated_data.items():
            setattr(target, field, value)
        target.save()
        record(request.user, "user.update", target.username, str(serializer.validated_data), request)
        return Response(UserSummarySerializer(target).data)
