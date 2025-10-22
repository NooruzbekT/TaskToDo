from celery import shared_task
from django.utils import timezone
from django.contrib.auth import get_user_model
from tasks.models import Task
from .models import Notification
from .services import notify_user
from django.utils.timezone import localtime

User = get_user_model()

@shared_task
def check_deadlines_and_notify():
    now = timezone.now()
    qs = (Task.objects
          .select_related("list", "assignee", "list__owner")
          .filter(is_done=False, due_at__isnull=False, due_at__lt=now))

    for task in qs:
        target = task.assignee or task.list.owner
        if Notification.objects.filter(user=target, task=task, type=Notification.TYPE_DEADLINE).exists():
            continue

        due_human = localtime(task.due_at).strftime("%d.%m %H:%M")
        msg = f"⛔ Просрочено: “{task.title}” (дедлайн был {due_human})"

        notify_user(
            user_id=target.id,
            notif_type=Notification.TYPE_DEADLINE,
            message=msg,
            task=task,
        )

@shared_task
def notify_task_assigned(task_id: int):
    task = Task.objects.select_related("assignee", "list").get(id=task_id)
    if not task.assignee_id:
        return
    due_human = task.due_at.astimezone().strftime("%d.%m %H:%M") if task.due_at else "без срока"
    msg = f'🆕 Вам назначена задача “{task.title}” (до {due_human}). Список: {task.list.name}.'

    notify_user(
        user_id=task.assignee_id,
        notif_type=Notification.TYPE_NEW_TASK,
        message=msg,
        task=task,
    )