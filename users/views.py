from __future__ import annotations
from django.contrib.auth import get_user_model
from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema, OpenApiResponse, OpenApiExample
from rest_framework_simplejwt.views import TokenRefreshView

from .serializers import (
    UserSerializer,
    RegisterSerializer,
    EmailTokenObtainPairSerializer,
)
from .utils import generate_bot_code

User = get_user_model()


class IsAdminOrSelf(permissions.BasePermission):
    """Доступ: админ или доступ только к собственным данным (для /me)."""
    def has_permission(self, request, view):
        # базовая проверка: аутентификация
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        return request.user.is_staff or obj.pk == request.user.pk

@extend_schema(tags=["users"])
class UsersViewSet(viewsets.ModelViewSet):
    """
    CRUD пользователей:
    - list/retrieve: только для админов
    - update/partial_update/destroy: админ
    - специальные действия:
        * POST /auth/users/register/ (AllowAny)
        * POST /auth/users/login/    (AllowAny)
        * GET/PATCH /auth/users/me/  (IsAuthenticated)
    """
    queryset = User.objects.all().order_by("-date_joined")
    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action in {"register", "login"}:
            return [permissions.AllowAny()]
        if self.action in {"me","issue_telegram_code"}:
            return [permissions.IsAuthenticated()]
        # остальные CRUD — только админ
        return [permissions.IsAdminUser()]

    # Отключим стандартный create(), чтобы пользователи создавались через register
    def create(self, request, *args, **kwargs):
        return Response({"detail": "Use /auth/users/register/."}, status=status.HTTP_405_METHOD_NOT_ALLOWED)

    @extend_schema(
        request=RegisterSerializer,
        responses={201: UserSerializer, 400: OpenApiResponse(description="Validation error")},
        examples=[
            OpenApiExample(
                "Пример запроса",
                value={"email": "user@example.com", "first_name": "Nooruzbek", "last_name": "Toktobaev", "password": "StrongPass123!", "password2": "StrongPass123!"},
            )
        ],
        tags=["auth"],
        summary="Регистрация пользователя",
    )
    @action(detail=False, methods=["post"], url_path="register", serializer_class=RegisterSerializer, permission_classes=[permissions.AllowAny])
    def register(self, request, *args, **kwargs):
        serializer = RegisterSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        request=EmailTokenObtainPairSerializer,
        responses={200: OpenApiResponse(response=EmailTokenObtainPairSerializer, description="JWT tokens + user")},
        examples=[
            OpenApiExample(
                "Успешный логин",
                value={"email": "nokatoktobaev@gmail.com", "password": "StrongPass123!"},
            )
        ],
        tags=["auth"],
        summary="Логин (JWT)",
        description="Возвращает JWT access/refresh и краткую информацию о пользователе.",
    )
    @action(detail=False, methods=["post"], url_path="login", permission_classes=[permissions.AllowAny])
    def login(self, request, *args, **kwargs):
        serializer = EmailTokenObtainPairSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)

    @extend_schema(
        responses={200: UserSerializer},
        tags=["auth"],
        summary="Текущий профиль",
        description="Получить или обновить профиль текущего пользователя.",
    )
    @action(detail=False, methods=["get", "patch"], url_path="me")
    def me(self, request, *args, **kwargs):
        if request.method == "GET":
            return Response(UserSerializer(request.user).data)

        # PATCH — частичное обновление first_name/last_name
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="me/telegram/code")
    def issue_telegram_code(self, request):
        """
        POST /api/user/me/telegram/code/
        Генерирует/обновляет PIN-код для привязки Telegram-бота. Требуется JWT.
        """
        user = request.user
        code = generate_bot_code(6)
        user.set_bot_code(code, ttl_minutes=10)
        return Response(
            {
                "code": code,
                "expires_at": user.code_expires_at,
                "ttl_minutes": 10,
            },
            status=status.HTTP_200_OK,
        )

class RefreshView(TokenRefreshView):
    permission_classes = [AllowAny]