from django.db import models
from django.conf import settings

class Notification(models.Model):
    TYPE_NEW_TASK = "new_task"
    TYPE_DEADLINE = "deadline_missed"
    TYPES = [(TYPE_NEW_TASK, "New task assigned"), (TYPE_DEADLINE, "Deadline missed")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=32, choices=TYPES)
    message = models.CharField(max_length=255)
    task = models.ForeignKey("tasks.Task", null=True, blank=True, on_delete=models.CASCADE)
    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
