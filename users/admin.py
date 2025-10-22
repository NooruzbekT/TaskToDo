from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active", "telegram_is_linked")
    list_filter = ("is_staff", "is_active", "telegram_is_linked")
    search_fields = ("email", "first_name", "last_name", "telegram_user_id")
    ordering = ("email",)
    readonly_fields = ("date_joined", "last_active_at", "created_at", "updated_at")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name")}),
        ("Telegram", {
            "fields": ("telegram_user_id", "telegram_chat_id", "telegram_is_linked", "bot_verification_code")
        }),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("date_joined", "last_active_at")}),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "password1", "password2", "is_staff", "is_superuser"),
        }),
    )
