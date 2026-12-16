from django.urls import path
from .admin_api import AdminUsersAPIView
urlpatterns = [path("admin/users", AdminUsersAPIView.as_view(), name="admin-users")]
