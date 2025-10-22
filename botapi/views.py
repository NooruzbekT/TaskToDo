import os

from drf_spectacular.utils import extend_schema
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.contrib.auth import get_user_model

from .permissions import IsBotWithSecret
from .serializers import LinkByCodeSerializer, ChatSerializer
from tasks.models import Task, TaskList

BOT_SECRET = os.getenv("BOT_SECRET")
BOT_TOKEN = os.getenv("BOT_TOKEN")
User = get_user_model()

@extend_schema(tags=["bot"])
class BotViewSet(viewsets.ViewSet):
    permission_classes = [IsBotWithSecret]

    def get_serializer_class(self):
        if self.action == "link_by_code":
            return LinkByCodeSerializer
        # все остальные экшены принимают только telegram_chat_id
        return ChatSerializer

    def get_serializer(self, *args, **kwargs):
        cls = self.get_serializer_class()
        return cls(*args, **kwargs)

    # ---------- AUTH / LINK ----------

    @action(detail=False, methods=["post"], url_path="link-by-code")
    def link_by_code(self, request):
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        code = s.validated_data["code"]
        t_user_id = s.validated_data["telegram_user_id"]
        t_chat_id = s.validated_data["telegram_chat_id"]

        user = get_object_or_404(User, bot_verification_code=code)
        now = timezone.now()
        if not user.code_expires_at or user.code_expires_at < now:
            return Response(
                {"detail": "Код истёк. Запросите новый в личном кабинете."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # проверка уникальности на уровне приложения (избежим IntegrityError)
        exist = User.objects.filter(telegram_user_id=t_user_id).exclude(id=user.id).first()
        if exist:
            return Response(
                {"detail": "Этот Telegram уже привязан к другому пользователю."},
                status=status.HTTP_409_CONFLICT
            )

        user.telegram_user_id = t_user_id
        user.telegram_chat_id = t_chat_id
        user.telegram_is_linked = True
        user.clear_bot_code()
        user.save(update_fields=[
            "telegram_user_id", "telegram_chat_id", "telegram_is_linked",
            "bot_verification_code", "code_generated_at", "code_expires_at"
        ])
        return Response({"status": "linked", "user_id": user.id})

    # ---------- WHO AM I ----------

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        """
        GET /api/bot/me?telegram_chat_id=123
        Возвращает: { ok, linked, is_admin, user_id, email }
        """
        s = self.get_serializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        chat_id = s.validated_data["telegram_chat_id"]

        user = User.objects.filter(telegram_chat_id=chat_id, telegram_is_linked=True).first()
        if not user:
            return Response({"ok": True, "linked": False, "is_admin": False})
        return Response({
            "ok": True,
            "linked": True,
            "is_admin": bool(user.is_staff),
            "user_id": user.id,
            "email": user.email,
        })

    # ---------- MY TASKS (для всех) ----------

    @action(detail=False, methods=["get"], url_path="tasks")
    def my_tasks(self, request):
        """
        GET /api/bot/tasks?telegram_chat_id=123
        Возвращает список задач, где пользователь — исполнитель.
        """
        s = self.get_serializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        chat_id = s.validated_data["telegram_chat_id"]

        user = get_object_or_404(User, telegram_chat_id=chat_id, telegram_is_linked=True)

        qs = (
            Task.objects
            .select_related("list", "assignee", "created_by")
            .filter(assignee=user)
            .order_by("is_done", "due_at", "id")
        )
        data = [{
            "id": t.id,
            "title": t.title,
            "due_at": t.due_at,                    # ISO в JSON
            "is_done": t.is_done,
            "list_id": t.list_id,
            "list_name": t.list.name if t.list_id else None,
            "assignee": t.assignee_id,
            "assignee_email": t.assignee.email if t.assignee_id else None,
            "created_by": t.created_by_id,
            "created_by_email": t.created_by.email if t.created_by_id else None,
        } for t in qs]
        return Response({"tasks": data})

    # ---------- COMPLETE ----------

    @action(detail=True, methods=["post"], url_path="complete")
    def complete_task(self, request, pk=None):
        """
        POST /api/bot/{task_id}/complete/
        Body: {"telegram_chat_id": 123}
        Разрешено только исполнителю или админу (на уровне TaskViewSet тоже проверяется).
        """
        s = self.get_serializer(data=request.data)
        s.is_valid(raise_exception=True)
        chat_id = s.validated_data["telegram_chat_id"]

        user = get_object_or_404(User, telegram_chat_id=chat_id, telegram_is_linked=True)
        task = get_object_or_404(Task.objects.select_related("assignee"), pk=pk)

        if not (user.is_staff or task.assignee_id == user.id):
            return Response({"detail": "Недостаточно прав."}, status=status.HTTP_403_FORBIDDEN)

        if task.is_done:
            return Response({"status": "already_completed"})

        task.is_done = True
        task.save(update_fields=["is_done"])  # updated_at авто
        return Response({"status": "ok", "task_id": task.id})

    # ---------- LISTS (ADMIN) ----------

    @action(detail=False, methods=["get"], url_path="lists")
    def lists(self, request):
        """
        GET /api/bot/lists?telegram_chat_id=123
        Только админ. Возвращает все списки.
        """
        s = self.get_serializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        chat_id = s.validated_data["telegram_chat_id"]

        user = get_object_or_404(User, telegram_chat_id=chat_id, telegram_is_linked=True)
        if not user.is_staff:
            return Response({"detail": "Только для администратора."}, status=status.HTTP_403_FORBIDDEN)

        qs = TaskList.objects.all().order_by("id")
        data = [{
            "id": lst.id,
            "name": lst.name,
            "owner_id": lst.owner_id,
            "owner_email": lst.owner.email if lst.owner_id else None,
            "tasks_count": lst.tasks.count(),
        } for lst in qs]
        return Response({"lists": data})

    @action(detail=False, methods=["get"], url_path=r"lists/(?P<list_id>\d+)/tasks")
    def list_tasks(self, request, list_id=None):
        """
        GET /api/bot/lists/<list_id>/tasks?telegram_chat_id=123
        Только админ. Задачи внутри списка.
        """
        s = self.get_serializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        chat_id = s.validated_data["telegram_chat_id"]

        user = get_object_or_404(User, telegram_chat_id=chat_id, telegram_is_linked=True)
        if not user.is_staff:
            return Response({"detail": "Только для администратора."}, status=status.HTTP_403_FORBIDDEN)

        qs = (
            Task.objects
            .select_related("list", "assignee", "created_by")
            .filter(list_id=list_id)
            .order_by("is_done", "due_at", "id")
        )
        data = [{
            "id": t.id,
            "title": t.title,
            "due_at": t.due_at,
            "is_done": t.is_done,
            "list_id": t.list_id,
            "list_name": t.list.name if t.list_id else None,
            "assignee": t.assignee_id,
            "assignee_email": t.assignee.email if t.assignee_id else None,
            "created_by": t.created_by_id,
            "created_by_email": t.created_by.email if t.created_by_id else None,
        } for t in qs]
        return Response({"tasks": data})

    # ---------- DELEGATED (ADMIN) ----------

    @action(detail=False, methods=["get"], url_path="delegated")
    def delegated(self, request):
        """
        GET /api/bot/delegated?telegram_chat_id=123
        Только админ. Задачи, назначенные (created_by) текущим админом.
        """
        s = self.get_serializer(data=request.query_params)
        s.is_valid(raise_exception=True)
        chat_id = s.validated_data["telegram_chat_id"]

        user = get_object_or_404(User, telegram_chat_id=chat_id, telegram_is_linked=True)
        if not user.is_staff:
            return Response({"detail": "Только для администратора."}, status=status.HTTP_403_FORBIDDEN)

        qs = (
            Task.objects
            .select_related("list", "assignee", "created_by")
            .filter(created_by=user)
            .order_by("is_done", "due_at", "id")
        )
        data = [{
            "id": t.id,
            "title": t.title,
            "due_at": t.due_at,
            "is_done": t.is_done,
            "list_id": t.list_id,
            "list_name": t.list.name if t.list_id else None,
            "assignee": t.assignee_id,
            "assignee_email": t.assignee.email if t.assignee_id else None,
            "created_by": t.created_by_id,
            "created_by_email": t.created_by.email if t.created_by_id else None,
        } for t in qs]
        return Response({"tasks": data})

    @action(detail=False, methods=["post"], url_path="push")
    def push(self, request):
        secret = request.headers.get("X-Bot-Secret")
        if secret != BOT_SECRET:
            return Response(status=status.HTTP_403_FORBIDDEN)

        user_id = request.data.get("user_id")
        text = request.data.get("text")

        user = User.objects.filter(id=user_id, telegram_is_linked=True).first()
        if not user or not user.telegram_chat_id:
            return Response({"ok": False, "reason": "not_linked"}, status=200)

        # 📤 здесь происходит фактическая отправка через aiogram
        from aiogram import Bot
        import asyncio
        bot = Bot(token=BOT_TOKEN)

        async def send():
            await bot.send_message(user.telegram_chat_id, text)
        asyncio.run(send())

        return Response({"ok": True}, status=200)
