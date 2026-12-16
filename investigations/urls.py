from django.urls import path
from .views import AlertListAPIView
urlpatterns = [path("alerts", AlertListAPIView.as_view(), name="alerts-list")]
