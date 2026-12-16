from django.urls import path

from .api import BeneficiaryDetailAPIView, BeneficiaryListAPIView

urlpatterns = [
    path("beneficiaries", BeneficiaryListAPIView.as_view(), name="api-beneficiaries"),
    path("beneficiaries/<int:id>", BeneficiaryDetailAPIView.as_view(), name="api-beneficiary-detail"),
]
