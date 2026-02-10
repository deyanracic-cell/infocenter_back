from rest_framework.permissions import BasePermission, SAFE_METHODS


class UserEditPermission(BasePermission):
    """
    Редактировать других пользователей может только администратор портала
    """

    def has_permission(self, request, view):
        if request.method not in SAFE_METHODS:
            return request.user.is_role_admin_or_super_admin()
        return True
