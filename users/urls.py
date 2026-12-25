from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import UserRegisterAPIView, UserViewSet

router = DefaultRouter()
router.register(r'users', UserViewSet, basename='user')

urlpatterns = [
    path('register/', UserRegisterAPIView.as_view(), name='register'),
    path('', include(router.urls)),
]