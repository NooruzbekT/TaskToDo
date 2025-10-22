from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema, OpenApiResponse
from django.utils.timezone import localtime

from .models import TaskList, Task
from .serializers import TaskListSerializer, TaskSerializer
from .permissions import IsOwnerListOrAdmin, IsTaskActionAllowed
from notifications.services import notify_user
from notifications.models import Notification

User = get_user_model()


@extend_schema(tags=["task_lists"])
class TaskListViewSet(viewsets.ModelViewSet):
    """Управление списками задач"""
    queryset = TaskList.objects.select_related("owner").all()
    serializer_class = TaskListSerializer
    permission_classes = [IsOwnerListOrAdmin]

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


@extend_schema(tags=["tasks"])
class TaskViewSet(viewsets.ModelViewSet):
    """Управление задачами"""
    queryset = Task.objects.select_related("list", "assignee", "created_by").all()
    serializer_class = TaskSerializer
    permission_classes = [IsTaskActionAllowed]

    def get_queryset(self):
        """Фильтры для удобства просмотра"""
        qs = super().get_queryset()
        is_done = self.request.query_params.get("is_done")
        if is_done in {"true", "false"}:
            qs = qs.filter(is_done=(is_done == "true"))

        assigned = self.request.query_params.get("assigned")
        if assigned == "me":
            qs = qs.filter(assignee=self.request.user)

        list_id = self.request.query_params.get("list_id")
        if list_id:
            qs = qs.filter(list_id=list_id)

        created_by = self.request.query_params.get("created_by")
        if created_by == "me":
            qs = qs.filter(created_by=self.request.user)

        return qs

    def perform_create(self, serializer):
        """Автоматически проставляем автора"""
        serializer.save(created_by=self.request.user)

    # ===== Дополнительные действия =====

    @extend_schema(summary="Отметить задачу выполненной")
    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        """Пометить задачу как выполненную"""
        task = self.get_object()
        user = request.user
        if not (user.is_staff or task.assignee_id == user.id):
            return Response(
                {"detail": "Только исполнитель или админ могут завершить задачу."},
                status=status.HTTP_403_FORBIDDEN,
            )
        task.is_done = True
        task.save(update_fields=["is_done", "updated_at"])
        return Response(TaskSerializer(task).data, status=200)

    @extend_schema(summary="Снять отметку о выполнении")
    @action(detail=True, methods=["post"])
    def uncomplete(self, request, pk=None):
        """Снять отметку о выполнении задачи"""
        task = self.get_object()
        user = request.user
        if not (user.is_staff or task.assignee_id == user.id):
            return Response(
                {"detail": "Только исполнитель или админ могут изменить статус выполнения."},
                status=status.HTTP_403_FORBIDDEN,
            )
        task.is_done = False
        task.save(update_fields=["is_done", "updated_at"])
        return Response(TaskSerializer(task).data, status=200)

    @extend_schema(
        summary="Назначить исполнителя",
        request={"application/json": {"type": "object", "properties": {"user_id": {"type": "integer"}}}},
        responses={200: OpenApiResponse(response=TaskSerializer)},
        tags=["tasks"],
    )
    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        """Назначить исполнителя задачи"""
        task = self.get_object()
        user = request.user

        user_id = request.data.get("user_id") or request.query_params.get("user_id")
        if not user_id:
            return Response({"detail": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            assignee = User.objects.get(pk=int(user_id))
        except (ValueError, User.DoesNotExist):
            return Response({"detail": "User not found"}, status=status.HTTP_404_NOT_FOUND)


        if not (user.is_staff or assignee.id == user.id):
            return Response(
                {"detail": "Назначать другого пользователя может только админ."},
                status=status.HTTP_403_FORBIDDEN,
            )

        task.assignee = assignee
        task.save(update_fields=["assignee", "updated_at"])
        due_human = localtime(task.due_at).strftime("%d.%m %H:%M") if task.due_at else "без срока"
        msg = f'🆕 Вам назначена задача “{task.title}” (до {due_human}). Список: {task.list.name}.'

        notify_user(
            user_id=assignee.id,
            notif_type=Notification.TYPE_NEW_TASK,  # "new_task"
            message=msg,
            task=task,
        )
        return Response(TaskSerializer(task).data, status=200)
