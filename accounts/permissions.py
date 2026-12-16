from rest_framework.permissions import BasePermission
from .models import User


class IsRole(BasePermission):
    allowed_roles = ()

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and (
            request.user.is_superuser or request.user.role in self.allowed_roles
        ))


class IsCustomer(IsRole):
    allowed_roles = (User.Role.CUSTOMER,)


class IsInvestigator(IsRole):
    allowed_roles = (User.Role.INVESTIGATOR,)


class IsAdminRole(IsRole):
    allowed_roles = (User.Role.ADMIN,)


class IsInvestigatorOrAdmin(IsRole):
    allowed_roles = (User.Role.INVESTIGATOR, User.Role.ADMIN)
