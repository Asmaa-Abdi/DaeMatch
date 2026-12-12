from rest_framework.permissions import BasePermission


class IsDeveloper(BasePermission):
    message = "This action is available to developer accounts only."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "developer")


class IsEmployer(BasePermission):
    message = "This action is available to employer accounts only."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == "employer")

class IsPlatformAdmin(BasePermission):
    """
    Allows access only to authenticated platform admins / staff users.
    """

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (
                getattr(user, "is_staff", False)
                or getattr(user, "is_superuser", False)
                or getattr(user, "role", None) == "admin"
            )
        )