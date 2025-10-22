from channels.generic.websocket import AsyncJsonWebsocketConsumer
import os
import redis.asyncio as redis

r = redis.from_url(os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0"), decode_responses=True)
ONLINE_SET = "ws_online"

class TasksConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated:
            await self.close(code=4401); return

        await self.channel_layer.group_add(f"user_{user.id}", self.channel_name)
        await r.sadd(ONLINE_SET, str(user.id))
        await self.accept()

    async def disconnect(self, code):
        user = self.scope.get("user")
        if user and user.is_authenticated:
            await self.channel_layer.group_discard(f"user_{user.id}", self.channel_name)
            await r.srem(ONLINE_SET, str(user.id))

    async def notify(self, event):
        await self.send_json(event["data"])
