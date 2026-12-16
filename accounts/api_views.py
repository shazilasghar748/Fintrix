from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import record
from .authentication import CsrfExemptSessionAuthentication
from .serializers import RegisterSerializer, LoginSerializer, UserSummarySerializer
from .session import sign_in, sign_out


class MeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSummarySerializer(request.user).data)


class RegisterAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSummarySerializer(user).data, status=status.HTTP_201_CREATED)


@method_decorator(csrf_protect, name="dispatch")
class LoginAPIView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        sign_in(request, user)  # VULN-V1 (see accounts/session.py)
        record(user, "auth.login", user.username, "API sign-in", request)
        return Response({"detail": "Login successful.", "user": UserSummarySerializer(user).data})


class LogoutAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        record(request.user, "auth.logout", request.user.username, "API sign-out", request)
        return sign_out(request, Response({"detail": "Logout successful."}))  # VULN-V1 (see accounts/session.py)


class ProfileAPIView(APIView):
    """PATCH /api/profile: update the signed-in user's own profile."""
    authentication_classes = [CsrfExemptSessionAuthentication]  # VULN-V8: the profile endpoint skips the CSRF check
    permission_classes = [IsAuthenticated]

    def patch(self, request):
        user = request.user
        # VULN-V5 (mass assignment): every submitted key is copied onto the user model, including
        # role, is_active and is_superuser. The secure version accepts only display_name and email.
        for field, value in request.data.items():
            setattr(user, field, value)
        user.save()
        record(user, "profile.update", user.username, ", ".join(request.data.keys()), request)
        return Response(UserSummarySerializer(user).data)

    def post(self, request):
        # Same update as PATCH, so a plain HTML form (which can only POST) can drive the CSRF test.
        return self.patch(request)
