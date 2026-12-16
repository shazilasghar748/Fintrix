from django.urls import path
from .admin_api import AdminUsersAPIView, AdminUserDetailAPIView

urlpatterns = [
    path("admin/users", AdminUsersAPIView.as_view(), name="api-admin-users"),
    path("admin/users/<int:id>", AdminUserDetailAPIView.as_view(), name="admin-user-detail"),
]
