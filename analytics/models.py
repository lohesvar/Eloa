from django.conf import settings
from django.db import models

from tasks.models import Task


class AnalyticsLog(models.Model):
    id = models.IntegerField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        db_column="user_id",
        on_delete=models.CASCADE,
        related_name="analytics_logs",
    )
    task = models.ForeignKey(
        Task,
        db_column="task_id",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="analytics_logs",
    )
    log_date = models.DateField()
    category = models.CharField(max_length=20)
    performance_percentage = models.FloatField()
    status = models.CharField(max_length=20)
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "analytics_log"
