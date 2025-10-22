from rest_framework import viewsets, permissions, status
from drf_spectacular.utils import extend_schema
from .models import Notification
from .serializers import NotificationSerializer
from rest_framework.decorators import action
from rest_framework.response import Response

@extend_schema(tags=["notifications"])
class NotificationViewSet(viewsets.ModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)

    @action(detail=False, methods=["post"], url_path="mark-read")
    def mark_read(self, request):
        ids = request.data.get("ids", [])
        Notification.objects.filter(user=request.user, id__in=ids).update(is_read=True)
        return Response({"ok": True}, status=status.HTTP_200_OK)
