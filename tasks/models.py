from django.conf import settings
from django.db import models


class Task(models.Model):
    id = models.IntegerField(primary_key=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        db_column="user_id",
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    title = models.CharField(max_length=250)
    description = models.TextField(null=True, blank=True)
    category = models.CharField(max_length=20)
    priority = models.CharField(max_length=10)
    status = models.CharField(max_length=20)
    due_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    is_measurable = models.BooleanField(default=False)
    target_value = models.FloatField(null=True, blank=True)
    actual_value = models.FloatField(null=True, blank=True)
    unit = models.CharField(max_length=50, null=True, blank=True)
    progress_assessment = models.CharField(
        max_length=30,
        null=True,
        blank=True,
    )
    notes = models.TextField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "task"


class DailyGoalProgress(models.Model):
    id = models.BigAutoField(primary_key=True)
    task = models.ForeignKey(
        Task,
        db_column="task_id",
        on_delete=models.CASCADE,
        related_name="daily_progress",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        db_column="user_id",
        on_delete=models.CASCADE,
        related_name="daily_goal_progress",
    )
    log_date = models.DateField()
    actual_value = models.DecimalField(
        max_digits=12,
        decimal_places=4,
    )
    target_value_snapshot = models.DecimalField(
        max_digits=12,
        decimal_places=4,
    )
    unit_snapshot = models.CharField(max_length=50)
    completion_percentage = models.DecimalField(
        max_digits=8,
        decimal_places=3,
    )
    notes = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "daily_goal_progress"
        ordering = ("-log_date", "-id")
        constraints = [
            models.UniqueConstraint(
                fields=("task", "log_date"),
                name="uq_daily_goal_progress_task_date",
            ),
            models.CheckConstraint(
                condition=models.Q(actual_value__gte=0),
                name="ck_daily_goal_progress_actual_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(target_value_snapshot__gt=0),
                name="ck_daily_goal_progress_target_positive",
            ),
            models.CheckConstraint(
                condition=models.Q(completion_percentage__gte=0),
                name="ck_daily_goal_progress_percentage_nonnegative",
            ),
        ]
        indexes = [
            models.Index(
                fields=("user", "log_date"),
                name="idx_goal_progress_user_date",
            ),
            models.Index(
                fields=("task", "log_date"),
                name="idx_goal_progress_task_date",
            ),
        ]
