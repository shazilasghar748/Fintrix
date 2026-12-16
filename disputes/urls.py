from django.urls import path
from .views import DisputeCreateAPIView, DisputeRecommendAPIView, DisputeApproveAPIView, DisputeReadAPIView

urlpatterns = [
    path("disputes", DisputeCreateAPIView.as_view(), name="disputes-create"),
    path("disputes/<int:id>", DisputeReadAPIView.as_view(), name="dispute-detail"),
    path("disputes/<int:id>/recommend", DisputeRecommendAPIView.as_view(), name="dispute-recommend"),
    path("disputes/<int:id>/approve", DisputeApproveAPIView.as_view(), name="dispute-approve"),
]
