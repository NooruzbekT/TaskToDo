from __future__ import annotations
from django.contrib.auth import get_user_model, authenticate
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Профиль пользователя (read-only для большинства полей)."""
    class Meta:
        model = User
        fields = (
            "id", "email", "first_name", "last_name",
            "telegram_user_id", "telegram_chat_id", "telegram_is_linked",
            "date_joined", "last_active_at",
        )
        read_only_fields = (
            "id", "email", "telegram_user_id", "telegram_chat_id",
            "telegram_is_linked", "date_joined", "last_active_at",
        )


class RegisterSerializer(serializers.ModelSerializer):
    """Регистрация пользователя с проверкой пароля и подтверждением."""
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    password2 = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "password", "password2")

    # noinspection PyMethodMayBeStatic
    def validate_email(self, value: str):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(_("User with this email already exists."))
        return value

    def validate(self, attrs):
        if attrs.get("password") != attrs.get("password2"):
            raise serializers.ValidationError({"password2": _("Passwords do not match.")})
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        validated_data.pop("password2", None)
        user = User.objects.create_user(**validated_data)
        user.set_password(password)
        user.save(update_fields=["password"])
        return user


class EmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Логин по email вместо username.
    Возвращает access/refresh токены SimpleJWT.
    """
    username_field = User.EMAIL_FIELD if hasattr(User, "EMAIL_FIELD") else "email"

    def validate(self, attrs):
        email = attrs.get(self.username_field)
        password = attrs.get("password")

        if email is None or password is None:
            raise AuthenticationFailed(_("Email and password are required."), "no_credentials")


        user = authenticate(
            request=self.context.get("request"),
            email=email,
            password=password,
        )
        if not user:
            try:
                user_obj = User.objects.get(email__iexact=email)
            except User.DoesNotExist:
                raise AuthenticationFailed(_("Invalid email or password."), "invalid_credentials")
            if not user_obj.check_password(password):
                raise AuthenticationFailed(_("Invalid email or password."), "invalid_credentials")
            if not user_obj.is_active:
                raise AuthenticationFailed(_("User inactive."), "inactive")
            user = user_obj

        data = super().validate({self.username_field: user.email, "password": password})
        # Дополнительно положим простую информацию о пользователе
        data["user"] = {
            "id": user.id,
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
        }
        return data
