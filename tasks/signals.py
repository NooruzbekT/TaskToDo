from django.db.models.signals import pre_save, post_save, post_delete
from django.dispatch import receiver
from .models import Task
from .services import broadcast_task_event
from notifications.models import Notification
from notifications.services import notify_user
from django.utils.timezone import localtime

def _recipients_for_task(task: Task) -> list[int]:
    ids = {task.list.owner_id, task.assignee_id, task.created_by_id}
    return [i for i in ids if i]


@receiver(pre_save, sender=Task)
def track_old_assignee(sender, instance: Task, **kwargs):
    if instance.pk:
        try:
            old = Task.objects.only("assignee_id").get(pk=instance.pk)
            instance._old_assignee_id = old.assignee_id
        except Task.DoesNotExist:
            instance._old_assignee_id = None
    else:
        instance._old_assignee_id = None


@receiver(post_save, sender=Task)
def on_task_saved(sender, instance: Task, created, **kwargs):
    action = "task_created" if created else "task_updated"
    broadcast_task_event(action, instance, _recipients_for_task(instance))

    assigned_now = bool(instance.assignee_id)
    assignee_changed = (
        (created and assigned_now) or
        (not created and assigned_now and getattr(instance, "_old_assignee_id", None) != instance.assignee_id)
    )
    if assignee_changed:

        due_human = localtime(instance.due_at).strftime("%d.%m %H:%M") if instance.due_at else "без срока"
        msg = f'🆕 Вам назначена задача “{instance.title}” (до {due_human}). Список: {instance.list.name}.'


        notify_user(
            user_id=instance.assignee_id,
            notif_type=Notification.TYPE_NEW_TASK,  # "new_task"
            message=msg,
            task=instance,
        )


@receiver(post_delete, sender=Task)
def on_task_deleted(sender, instance: Task, **kwargs):
    broadcast_task_event("task_deleted", instance, _recipients_for_task(instance))
