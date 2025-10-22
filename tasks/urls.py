# tasks/urls.py
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import TaskListViewSet, TaskViewSet

router = DefaultRouter()
router.register(r"lists", TaskListViewSet, basename="tasklists")
router.register(r"", TaskViewSet, basename="tasks")

urlpatterns = router.urls
