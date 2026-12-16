from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsCustomer
from audit.services import record
from .models import Beneficiary


class BeneficiarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Beneficiary
        fields = ["id", "name", "recipient_username", "created_at"]
        read_only_fields = ["id", "created_at"]


class BeneficiaryListAPIView(APIView):
    """GET and POST /api/beneficiaries: list the signed-in customer's saved payees, or add one."""
    permission_classes = [IsAuthenticated, IsCustomer]

    def get(self, request):
        rows = Beneficiary.objects.filter(owner=request.user)
        return Response(BeneficiarySerializer(rows, many=True).data)

    def post(self, request):
        name = str(request.data.get("name", "")).strip()[:80]
        username = str(request.data.get("recipient_username", "")).strip()
        if not name or not username:
            return Response({"detail": "Enter a name and a recipient username."}, status=status.HTTP_400_BAD_REQUEST)
        if username == request.user.username:
            return Response({"detail": "You cannot save yourself as a payee."}, status=status.HTTP_400_BAD_REQUEST)
        if not User.objects.filter(username=username, role=User.Role.CUSTOMER).exists():
            return Response({"detail": "No customer has that username."}, status=status.HTTP_400_BAD_REQUEST)
        beneficiary = Beneficiary.objects.create(owner=request.user, name=name, recipient_username=username)
        record(request.user, "beneficiary.add", username, name, request)
        return Response(BeneficiarySerializer(beneficiary).data, status=status.HTTP_201_CREATED)


class BeneficiaryDetailAPIView(APIView):
    """DELETE /api/beneficiaries/{id}: remove a saved payee."""
    permission_classes = [IsAuthenticated, IsCustomer]

    def delete(self, request, id):
        # VULN-V15 (broken object-level authorization on delete): the payee is looked up by id alone, so a
        # customer can delete another customer's saved payee. The secure version filters by owner=request.user.
        beneficiary = get_object_or_404(Beneficiary, id=id, owner=request.user)  # Hardened (V15): owner only
        name = beneficiary.name
        beneficiary.delete()
        record(request.user, "beneficiary.remove", str(id), name, request)
        return Response(status=status.HTTP_204_NO_CONTENT)
