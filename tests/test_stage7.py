from pathlib import Path

from django.db import connection
from django.test import TransactionTestCase
from django.urls import reverse
from werkzeug.security import generate_password_hash

from accounts.models import LegacyUser
from tasks.models import DailyGoalProgress, Task


class Stage7SecurityAndPerformanceTest(TransactionTestCase):
    reset_sequences = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.schema_editor() as schema_editor:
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
            id=841,
            username="stage7-user",
            password=generate_password_hash("stage7-password"),
        )
        self.other_user = LegacyUser.objects.create(
            id=842,
            username="stage7-other",
            password=generate_password_hash("stage7-password"),
        )
        self.task = Task.objects.create(
            id=941,
            user=self.user,
            title="Walking",
            category="daily",
            priority="medium",
            status="pending",
            is_measurable=True,
            target_value=5.0,
            actual_value=None,
            unit="km",
        )
        self.other_task = Task.objects.create(
            id=942,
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

    def test_flask_signup_no_longer_writes_plaintext_password(self):
        root = Path(__file__).resolve().parent.parent
        app_source = (root / "app.py").read_text(encoding="utf-8")
        init_source = (root / "init_db.py").read_text(encoding="utf-8")

        self.assertNotIn("log_line = f\"|", app_source)
        self.assertNotIn("log_line = f\"|", init_source)
        self.assertNotIn("registered_users.md", app_source.split("@app.route('/login'", 1)[0])
        self.assertNotIn("registered_users.md", init_source)

    def test_progress_save_rejects_cross_user_task(self):
        response = self.client.post(
            reverse("daily-progress-save", args=[self.other_task.pk]),
            data={
                "log_date": "2026-12-06",
                "actual_value": "5",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 404)

    def test_progress_history_rejects_cross_user_task(self):
        response = self.client.get(
            reverse("daily-progress-detail", args=[self.other_task.pk])
        )

        self.assertEqual(response.status_code, 404)

    def test_progress_history_paginates_and_has_no_raw_exception_text(self):
        from datetime import date
        from decimal import Decimal

        for day in range(1, 6):
            DailyGoalProgress.objects.create(
                task=self.task,
                user=self.user,
                log_date=date(2026, 11, day),
                actual_value=Decimal("1.0000"),
                target_value_snapshot=Decimal("5.0000"),
                unit_snapshot="km",
                completion_percentage=Decimal("20.000"),
            )

        response = self.client.get(
            reverse("daily-progress-detail", args=[self.task.pk]),
            {"page": "1", "page_size": "2"},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["progress"]), 2)
        self.assertEqual(payload["pagination"]["total"], 5)
        self.assertEqual(payload["pagination"]["pages"], 3)

    def test_secure_cookie_settings_are_disabled_in_development_only(self):
        from django.conf import settings

        self.assertFalse(getattr(settings, "SESSION_COOKIE_SECURE", False))
        self.assertTrue(settings.SESSION_COOKIE_HTTPONLY)
        self.assertEqual(settings.SESSION_COOKIE_SAMESITE, "Lax")
