from django.contrib.auth.hashers import check_password, make_password
from django.db import models


class LegacyUser(models.Model):
    id = models.IntegerField(primary_key=True)
    username = models.CharField(max_length=80, unique=True)
    password = models.CharField(
        max_length=256,
        db_column="password_hash",
    )
    created_at = models.DateTimeField(null=True, blank=True)

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    class Meta:
        managed = False
        db_table = "user"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last_login = None

    @property
    def last_login(self):
        return self._last_login

    @last_login.setter
    def last_login(self, value):
        self._last_login = value

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            update_fields = set(update_fields)
            if "last_login" in update_fields:
                update_fields.discard("last_login")
                if not update_fields:
                    return
                kwargs["update_fields"] = update_fields
        return super().save(*args, **kwargs)

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    @property
    def password_hash(self):
        return self.password

    @password_hash.setter
    def password_hash(self, value):
        self.password = value

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    def get_session_auth_hash(self):
        from django.conf import settings
        from django.utils.crypto import salted_hmac

        return salted_hmac(
            "django.contrib.auth.hashers.LegacyUser",
            self.password,
            secret=getattr(settings, "SECRET_KEY", ""),
        ).hexdigest()

    @property
    def is_active(self):
        return True

    @property
    def is_staff(self):
        return False

    def has_perm(self, perm, obj=None):
        return False

    def has_module_perms(self, app_label):
        return False

    def __str__(self):
        return self.username
