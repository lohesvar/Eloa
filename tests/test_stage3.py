from datetime import date
from decimal import Decimal

from django.db import connection
from django.test import TransactionTestCase
from django.urls import reverse
from werkzeug.security import generate_password_hash

from accounts.models import LegacyUser
from tasks.models import DailyGoalProgress, Task


class Stage3DailyProgressBackendTest(TransactionTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.schema_editor() as schema_editor:
            for model in (LegacyUser, Task):
                try:
                    model.objects.all()._raw_delete(connection.alias)
                except Exception:
                    pass
            try:
                schema_editor.create_model(LegacyUser)
            except Exception:
                pass
            try:
                schema_editor.create_model(Task)
            except Exception:
                pass

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as schema_editor:
            try:
                schema_editor.delete_model(Task)
            except Exception:
                pass
            try:
                schema_editor.delete_model(LegacyUser)
            except Exception:
                pass
        super().tearDownClass()

    def setUp(self):
        DailyGoalProgress.objects.all()._raw_delete(connection.alias)
        Task.objects.all()._raw_delete(connection.alias)
        LegacyUser.objects.all()._raw_delete(connection.alias)

        self.user = LegacyUser.objects.create(
            id=801,
            username="stage3-user",
            password=generate_password_hash("stage3-password"),
        )
        self.other_user = LegacyUser.objects.create(
            id=802,
            username="stage3-other",
            password=generate_password_hash("stage3-password"),
        )
        self.task = Task.objects.create(
            id=901,
            user=self.user,
            title="Walking",
            category="daily",
            priority="high",
            status="pending",
            is_measurable=True,
            target_value=5.0,
            actual_value=None,
            unit="km",
        )
        self.other_task = Task.objects.create(
            id=902,
            user=self.other_user,
            title="Reading",
            category="daily",
            priority="medium",
            status="pending",
            is_measurable=True,
            target_value=30.0,
            actual_value=None,
            unit="pages",
        )
        self.client.force_login(self.user)

    def save_url(self, task=None):
        task = task or self.task
        return reverse("daily-progress-save", args=[task.pk])

    def test_task_creation_does_not_create_progress(self):
        self.assertFalse(
            DailyGoalProgress.objects.filter(task=self.task).exists()
        )

    def test_create_and_update_same_date_has_one_record(self):
        response = self.client.post(
            self.save_url(),
            data={
                "log_date": "2026-12-01",
                "actual_value": "3",
                "notes": "Monday walk",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            DailyGoalProgress.objects.filter(task=self.task).count(),
            1,
        )

        response = self.client.put(
            self.save_url(),
            data={
                "log_date": "2026-12-01",
                "actual_value": "4",
                "notes": "Updated walk",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        progress = DailyGoalProgress.objects.get(
            task=self.task,
            log_date=date(2026, 12, 1),
        )
        self.assertEqual(progress.actual_value, Decimal("4.0000"))
        self.assertEqual(progress.completion_percentage, Decimal("80.000"))
        self.assertEqual(
            DailyGoalProgress.objects.filter(task=self.task).count(),
            1,
        )

    def test_explicit_zero_is_logged(self):
        response = self.client.post(
            self.save_url(),
            data={
                "log_date": "2026-12-02",
                "actual_value": "0",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        progress = DailyGoalProgress.objects.get(
            task=self.task,
            log_date=date(2026, 12, 2),
        )
        self.assertEqual(progress.actual_value, Decimal("0.0000"))
        self.assertEqual(progress.completion_percentage, Decimal("0.000"))

    def test_missing_date_is_not_logged(self):
        detail_url = reverse(
            "daily-progress-detail",
            args=[self.task.pk],
        )
        response = self.client.get(
            detail_url,
            {"log_date": "2026-12-03"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["progress"], None)
        self.assertEqual(response.json()["status"], "not_logged")

    def test_above_target_preserves_over_percentage(self):
        response = self.client.post(
            self.save_url(),
            data={
                "log_date": "2026-12-04",
                "actual_value": "7",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        progress = DailyGoalProgress.objects.get(
            task=self.task,
            log_date=date(2026, 12, 4),
        )
        self.assertEqual(progress.actual_value, Decimal("7.0000"))
        self.assertEqual(progress.completion_percentage, Decimal("140.000"))

    def test_negative_progress_is_rejected(self):
        response = self.client.post(
            self.save_url(),
            data={
                "log_date": "2026-12-05",
                "actual_value": "-1",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            DailyGoalProgress.objects.filter(task=self.task).exists()
        )

    def test_historical_snapshot_survives_target_change(self):
        response = self.client.post(
            self.save_url(),
            data={
                "log_date": "2026-12-06",
                "actual_value": "3",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        progress = DailyGoalProgress.objects.get(
            task=self.task,
            log_date=date(2026, 12, 6),
        )
        self.task.target_value = 7.0
        self.task.unit = "kilometers"
        self.task.save(update_fields=["target_value", "unit"])

        response = self.client.put(
            self.save_url(),
            data={
                "log_date": "2026-12-06",
                "actual_value": "4",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        progress.refresh_from_db()
        self.assertEqual(progress.actual_value, Decimal("4.0000"))
        self.assertEqual(progress.target_value_snapshot, Decimal("5.0000"))
        self.assertEqual(progress.unit_snapshot, "km")

    def test_task_completion_is_explicit_and_separate(self):
        response = self.client.post(
            self.save_url(),
            data={
                "log_date": "2026-12-07",
                "actual_value": "3",
                "mark_task_complete": False,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "pending")

        response = self.client.post(
            self.save_url(),
            data={
                "log_date": "2026-12-07",
                "actual_value": "5",
                "mark_task_complete": True,
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "completed")

        progress = DailyGoalProgress.objects.get(
            task=self.task,
            log_date=date(2026, 12, 7),
        )
        self.assertEqual(progress.completion_percentage, Decimal("100.000"))

    def test_cross_user_save_is_rejected(self):
        response = self.client.post(
            self.save_url(self.other_task),
            data={
                "log_date": "2026-12-08",
                "actual_value": "10",
            },
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(
            DailyGoalProgress.objects.filter(task=self.other_task).exists()
        )

    def test_cross_user_history_is_rejected(self):
        detail_url = reverse(
            "daily-progress-detail",
            args=[self.other_task.pk],
        )
        response = self.client.get(detail_url)
        self.assertEqual(response.status_code, 404)
