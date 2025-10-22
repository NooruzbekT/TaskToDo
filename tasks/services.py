from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

def broadcast_task_event(action: str, task, recipients: list[int]):
    """
    Рассылаем событие в группы пользователей: user_{id}
    action: 'task.created' | 'task.updated' | 'task.deleted'
    """
    if not recipients:
        return
    payload = {
        "type": action,
        "task": {
            "id": task.id,
            "title": getattr(task, "title", None),
            "is_done": getattr(task, "is_done", None),
            "list_id": getattr(task, "list_id", None),
            "assignee_id": getattr(task, "assignee_id", None),
            "due_at": getattr(task, "due_at", None).isoformat() if getattr(task, "due_at", None) else None,
        }
    }
    layer = get_channel_layer()
    for uid in set(filter(None, recipients)):
        async_to_sync(layer.group_send)(
            f"user_{uid}",
            {"type": "task_event", "payload": payload}
        )
