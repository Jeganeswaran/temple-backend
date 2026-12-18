"""Shared role and ownership permissions. The backend is the authority — never rely on the UI."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


def is_moderator(user) -> bool:
    return bool(user and user.is_authenticated and getattr(user, "is_moderator", False))


class IsModerator(BasePermission):
    message = "Moderator access is required."

    def has_permission(self, request, view):
        return is_moderator(request.user)


class IsModeratorOrReadOnly(BasePermission):
    message = "Moderator access is required to change this resource."

    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or is_moderator(request.user)


class IsOwnerOrModerator(BasePermission):
    """Object-level: the object's `owner_field` must be the requesting user, unless they moderate."""

    owner_field = "user"

    def has_object_permission(self, request, view, obj):
        if is_moderator(request.user):
            return True
        owner_field = getattr(view, "owner_field", self.owner_field)
        return getattr(obj, f"{owner_field}_id", None) == request.user.pk
