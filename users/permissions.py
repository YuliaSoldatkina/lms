from rest_framework.permissions import BasePermission


class IsModerator(BasePermission):
    """Проверка, что пользователь состоит в группе 'Модераторы'."""
    def has_permission(self, request, view):
        return request.user.groups.filter(name='Модераторы').exists()


class IsOwner(BasePermission):
    """Проверка, что пользователь является владельцем объекта."""
    def has_object_permission(self, request, view, obj):
        # obj — это конкретный курс или урок
        return obj.owner == request.user