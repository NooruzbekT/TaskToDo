from django.urls import path
from .views import RefreshView
from rest_framework.routers import DefaultRouter
from .views import UsersViewSet

router = DefaultRouter()
router.register("", UsersViewSet, basename="users")

path("refresh/", RefreshView.as_view(), name="token_refresh"),
urlpatterns = router.urls
