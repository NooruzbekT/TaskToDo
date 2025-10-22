from typing import Optional
import jwt
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from channels.middleware import BaseMiddleware
from channels.db import database_sync_to_async
from rest_framework_simplejwt.tokens import AccessToken

User = get_user_model()

@database_sync_to_async
def _get_user(user_id: int) -> Optional[User]:
    try:
        return User.objects.get(id=user_id)
    except User.DoesNotExist:
        return None

class JWTAuthMiddleware(BaseMiddleware):
    """
    Поддерживает:
      - Header:  Authorization: Bearer <access>
      - Query:   ws://.../ws/tasks/?token=<access>
    Если токен валиден — кладёт пользователя в scope["user"].
    """
    async def __call__(self, scope, receive, send):
        user = AnonymousUser()

        # 1) Header
        headers = dict(scope.get("headers", []))
        auth_hdr = headers.get(b"authorization")
        token = None
        if auth_hdr:
            try:
                kind, tok = auth_hdr.decode().split(" ", 1)
                if kind.lower() == "bearer":
                    token = tok.strip()
            except Exception:
                pass

        # 2) Query ?token=
        if not token:
            qs = scope.get("query_string", b"").decode()
            for part in qs.split("&"):
                if part.startswith("token="):
                    token = part.split("=", 1)[1]
                    break

        if token:
            try:
                validated = AccessToken(token)
                u = await _get_user(int(validated["user_id"]))
                if u:
                    scope["user"] = u
                    return await super().__call__(scope, receive, send)
            except jwt.exceptions.InvalidTokenError:
                pass

        scope["user"] = user
        return await super().__call__(scope, receive, send)
