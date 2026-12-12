from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.backends import BaseBackend
from werkzeug.security import check_password_hash


class LegacyUserBackend(BaseBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or password is None:
            return None

        user_model = get_user_model()
        try:
            user = user_model._default_manager.get(username=username)
        except user_model.DoesNotExist:
            return None

        encoded = user.password or ""

        try:
            django_verified = check_password(password, encoded)
        except (TypeError, ValueError):
            django_verified = False

        if django_verified:
            return user

        try:
            werkzeug_verified = check_password_hash(encoded, password)
        except (TypeError, ValueError):
            werkzeug_verified = False

        if not werkzeug_verified:
            return None

        user.set_password(password)
        user.save(update_fields=["password"])
        return user

    def get_user(self, user_id):
        user_model = get_user_model()
        try:
            return user_model._default_manager.get(pk=user_id)
        except (user_model.DoesNotExist, TypeError, ValueError):
            return None
