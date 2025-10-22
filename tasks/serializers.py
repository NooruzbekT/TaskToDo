from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import TaskList, Task

User = get_user_model()


class TaskListSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskList
        fields = ("id", "name", "owner", "created_at")
        read_only_fields = ("id", "owner", "created_at")

    def create(self, validated_data):
        validated_data["owner"] = self.context["request"].user
        return super().create(validated_data)


class TaskSerializer(serializers.ModelSerializer):
    assignee_email = serializers.SerializerMethodField(read_only=True)
    list_name = serializers.ReadOnlyField(source="list.name")

    class Meta:
        model = Task
        fields = (
            "id", "title", "description", "due_at", "is_done",
            "assignee", "assignee_email", "list", "list_name",
            "created_by", "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_by", "created_at", "updated_at")

    def get_assignee_email(self, obj):
        return obj.assignee.email if obj.assignee else None

    def validate(self, attrs):
        """Проверка прав на назначение и изменение"""
        user = self.context["request"].user
        is_admin = user.is_staff

        # Создание задачи
        if self.instance is None:
            assignee = attrs.get("assignee")
            if not is_admin and assignee and assignee != user:
                raise serializers.ValidationError(
                    {"assignee": "Обычный пользователь может назначить исполнителем только себя."}
                )

        # Обновление задачи
        else:
            # Если обычный юзер пытается менять чужую задачу
            if not is_admin and self.instance.created_by != user and self.instance.assignee != user:
                raise serializers.ValidationError(
                    "Вы можете изменять только свои задачи или те, где вы исполнитель."
                )

            # Если обычный юзер меняет исполнителя на кого-то другого
            if not is_admin and "assignee" in attrs:
                new_assignee = attrs["assignee"]
                if new_assignee and new_assignee != user:
                    raise serializers.ValidationError(
                        {"assignee": "Назначать другого пользователя может только админ."}
                    )

        return attrs

    def create(self, validated_data):
        validated_data["created_by"] = self.context["request"].user
        return super().create(validated_data)
