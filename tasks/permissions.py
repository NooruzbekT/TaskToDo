from rest_framework.permissions import BasePermission, SAFE_METHODS

class IsOwnerListOrAdmin(BasePermission):
    """Доступ к спискам задач:
    - Все пользователи могут просматривать списки.
    - Только админ может создавать, изменять и удалять списки.
    """
    def has_permission(self, request, view):
        # безопасные методы (GET, HEAD, OPTIONS) — всем аутентифицированным
        if request.method in SAFE_METHODS:
            return request.user and request.user.is_authenticated
        # редактировать — только админ
        return request.user.is_staff

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True

        return request.user.is_staff


class IsTaskActionAllowed(BasePermission):
    """Доступ к задачам:
    - Смотреть может любой аутентифицированный пользователь.
    - Изменять/помечать/назначать может только админ или исполнитель.
    """
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        user = request.user
        if request.method in SAFE_METHODS:
            return True
        # разрешаем изменение, если админ или исполнитель
        if user.is_staff:
            return True
        # если пользователь исполнитель задачи
        if obj.assignee_id == user.id:
            return True
        # если пользователь — создатель (опционально, можно включить)
        if obj.created_by_id == user.id:
            return True
        return False
