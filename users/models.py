from __future__ import annotations
from django.db import models
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.utils import timezone
from django.core.validators import MinLengthValidator
from datetime import timedelta

class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            # для регистрации через бот/временные аккаунты можно оставить пустым и задать позже
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_active", True)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Кастомный пользователь с логином по email и связкой с Telegram.
    Поддерживает:
      - email как уникальный идентификатор
      - telegram_user_id / telegram_chat_id для бота
      - verification code для привязки бота
    """

    # Базовые поля
    email = models.EmailField("Email", unique=True, db_index=True)
    first_name = models.CharField("Имя", max_length=150, blank=True)
    last_name = models.CharField("Фамилия", max_length=150, blank=True)

    # Статусы/служебные
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    # Активность
    last_active_at = models.DateTimeField(null=True, blank=True)

    # Telegram-связка
    telegram_user_id = models.BigIntegerField(
        "Telegram user id", null=True, blank=True, help_text="user.id из Telegram"
    )
    telegram_chat_id = models.BigIntegerField(
        "Telegram chat id", null=True, blank=True, help_text="chat.id для личного чата с ботом"
    )
    telegram_is_linked = models.BooleanField(
        default=False, help_text="Флаг успешной привязки аккаунта к Telegram"
    )

    # Код подтверждения для привязки бота (пин)
    bot_verification_code = models.CharField(
        max_length=8, null=True, blank=True, validators=[MinLengthValidator(4)],
        help_text="Код для привязки Telegram-бота к учётке"
    )
    code_generated_at = models.DateTimeField(null=True, blank=True)
    code_expires_at = models.DateTimeField(null=True, blank=True)

    # Аудит
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []  # при createsuperuser дополнительно не требуем username

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Пользователь"
        verbose_name_plural = "Пользователи"
        constraints = [
            # Гарантируем уникальность telegram_user_id, если он задан (NULL допускается у разных пользователей)
            models.UniqueConstraint(
                fields=["telegram_user_id"],
                name="uniq_telegram_user_id_when_set",
                condition=models.Q(telegram_user_id__isnull=False),
            ),
            models.UniqueConstraint(
                fields=["telegram_chat_id"],
                name="uniq_telegram_chat_id_when_set",
                condition=models.Q(telegram_chat_id__isnull=False),
            ),
        ]

    def __str__(self) -> str:
        return self.email

    # Удобные helpers (пригодятся в API/боте)
    @property
    def full_name(self) -> str:
        fn = (self.first_name or "").strip()
        ln = (self.last_name or "").strip()
        return (fn + " " + ln).strip() or self.email

    def mark_active(self):
        self.last_active_at = timezone.now()
        self.save(update_fields=["last_active_at"])

    def set_bot_code(self, code: str, ttl_minutes: int = 10):
        self.bot_verification_code = code
        now = timezone.now()
        self.code_generated_at = now
        self.code_expires_at = now + timedelta(minutes=ttl_minutes)
        self.save(update_fields=["bot_verification_code", "code_generated_at", "code_expires_at"])

    def clear_bot_code(self):
        self.bot_verification_code = None
        self.code_generated_at = None
        self.code_expires_at = None
        self.save(update_fields=["bot_verification_code", "code_generated_at", "code_expires_at"])
