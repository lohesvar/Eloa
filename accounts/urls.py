from django.urls import path

from .views import django_health, django_login, django_logout


urlpatterns = [
    path("login/", django_login, name="django-login"),
    path("logout/", django_logout, name="django-logout"),
    path("health/", django_health, name="django-health"),
]
