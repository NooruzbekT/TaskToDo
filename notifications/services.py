import os
import redis
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from .models import Notification
from .telegram_client import send_telegram_message

REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
r = redis.Redis.from_url(REDIS_URL, decode_responses=True)
ONLINE_SET = "ws_online"

def is_online(user_id: int) -> bool:
    return r.sismember(ONLINE_SET, str(user_id))

def ws_push(user_id: int, data: dict):
    layer = get_channel_layer()
    async_to_sync(layer.group_send)(
        f"user_{user_id}",
        {"type": "notify", "data": {"type": "notification", "data": data}},
    )

def notify_user(user_id: int, notif_type: str, message: str, task=None):
    notif = Notification.objects.create(
        user_id=user_id, type=notif_type, message=message, task=task
    )
    data = {
        "id": notif.id,
        "type": notif.type,
        "message": notif.message,
        "task_id": task.id if task else None,   # <= полезно фронту
        "is_read": notif.is_read,
        "created_at": notif.created_at.isoformat(),
    }
    if is_online(user_id):
        ws_push(user_id, data)
    else:
        send_telegram_message(user_id, notif.message)

