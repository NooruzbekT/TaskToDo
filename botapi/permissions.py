from rest_framework.permissions import BasePermission
from django.conf import settings

class IsBotWithSecret(BasePermission):
    def has_permission(self, request, view):
        return request.headers.get("X-Bot-Secret") == getattr(settings, "BOT_SECRET", None)