import os
from django.core.asgi import get_asgi_application
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.urls import path

from tasks.consumers import TasksConsumer
from TaskToDo.middleware import JWTAuthMiddleware  # твой middleware

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "TaskToDo.settings")

django_asgi_app = get_asgi_application()

websocket_urlpatterns = [
    path("ws/tasks/", TasksConsumer.as_asgi()),
]

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": AllowedHostsOriginValidator(
        JWTAuthMiddleware(
            URLRouter(websocket_urlpatterns)
        )
    ),
})
