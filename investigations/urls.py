from django.urls import path
from .views import AlertListAPIView, AlertResolveAPIView

urlpatterns = [
    path("alerts", AlertListAPIView.as_view(), name="alerts-list"),
    path("alerts/<int:id>/resolve", AlertResolveAPIView.as_view(), name="alert-resolve"),
]
