from rest_framework.permissions import BasePermission


class IsModerator(BasePermission):
    """Проверка, что пользователь состоит в группе 'Модераторы'."""
    def has_permission(self, request, view):
        return request.user.groups.filter(name='Модераторы').exists()


class IsNotModerator(BasePermission):
    """Проверка, что пользователь НЕ состоит в группе 'Модераторы'."""
    def has_permission(self, request, view):
        return not request.user.groups.filter(name='Модераторы').exists()


class IsOwner(BasePermission):
    """Проверка, что пользователь является владельцем объекта."""
    def has_object_permission(self, request, view, obj):
        return obj.owner == request.user