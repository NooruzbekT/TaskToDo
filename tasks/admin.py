from django.contrib import admin
from .models import TaskList, Task

@admin.register(TaskList)
class TaskListAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "owner", "created_at")
    search_fields = ("name", "owner__email")
    list_filter = ("created_at",)

@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "list", "assignee", "is_done", "due_at", "created_by", "created_at")
    list_filter = ("is_done", "due_at", "created_at")
    search_fields = ("title", "description", "assignee__email")
