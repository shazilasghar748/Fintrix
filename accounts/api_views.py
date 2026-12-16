from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.services import record
from .serializers import RegisterSerializer, LoginSerializer, UserSummarySerializer
from .throttle import LOCKED_MESSAGE, clear_user, is_locked, record_failure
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
        # Hardened (no lockout on password sign-in was found in the audit): repeated failures are limited.
        username = request.data.get("username", "")
        ip = request.META.get("REMOTE_ADDR")
        if is_locked(username, ip):
            return Response({"detail": LOCKED_MESSAGE}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            record_failure(username, ip)
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        user = serializer.validated_data["user"]
        clear_user(username)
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
    # Hardened (V8): default SessionAuthentication, so writes need the CSRF token.
    permission_classes = [IsAuthenticated]

    def patch(self, request):
        user = request.user
        # VULN-V5 (mass assignment): every submitted key is copied onto the user model, including
        # role, is_active and is_superuser. The secure version accepts only display_name and email.
        # Hardened (V5): only display_name and email are writable. Anything else is refused, not ignored.
        allowed = {'display_name', 'email'}
        rejected = sorted(set(request.data.keys()) - allowed)
        if rejected:
            return Response({'detail': 'Fields not editable: ' + ', '.join(rejected)}, status=status.HTTP_400_BAD_REQUEST)
        for field in allowed & set(request.data.keys()):
            setattr(user, field, request.data[field])
        user.save()
        record(user, "profile.update", user.username, ", ".join(request.data.keys()), request)
        return Response(UserSummarySerializer(user).data)

    def post(self, request):
        # Same update as PATCH, so a plain HTML form (which can only POST) can drive the CSRF test.
        return self.patch(request)
