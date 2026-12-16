from django.urls import path
from .views import AuditListAPIView

urlpatterns = [path("audit", AuditListAPIView.as_view(), name="audit-list")]
