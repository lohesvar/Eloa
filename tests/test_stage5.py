from datetime import date
from decimal import Decimal

from django.db import connection
from django.test import TransactionTestCase
from django.urls import reverse
from werkzeug.security import generate_password_hash

from accounts.models import LegacyUser
from analytics.services import calculate_goal_analytics
from tasks.models import DailyGoalProgress, Task


class Stage5GoalAnalyticsTest(TransactionTestCase):
    reset_sequences = False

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
            id=821,
            username="stage5-user",
            password=generate_password_hash("stage5-password"),
        )
        self.other_user = LegacyUser.objects.create(
            id=822,
            username="stage5-other",
            password=generate_password_hash("stage5-password"),
        )
        self.task = Task.objects.create(
            id=921,
            user=self.user,
            title="Walking",
            category="daily",
            priority="medium",
            status="pending",
            is_measurable=True,
            target_value=5.0,
            actual_value=999.0,
            unit="km",
        )
        self.other_task = Task.objects.create(
            id=922,
            user=self.other_user,
            title="Reading",
            category="daily",
            priority="medium",
            status="pending",
            is_measurable=True,
            target_value=30.0,
            actual_value=999.0,
            unit="pages",
        )
        self.client.force_login(self.user)

    def create_progress(self, log_date, actual, target="5", unit="km", percentage=None):
        actual_decimal = Decimal(actual)
        target_decimal = Decimal(target)
        if percentage is None:
            percentage = actual_decimal * Decimal("100") / target_decimal
            percentage = percentage.quantize(Decimal("0.001"))
        return DailyGoalProgress.objects.create(
            task=self.task,
            user=self.user,
            log_date=log_date,
            actual_value=actual_decimal.quantize(Decimal("0.0001")),
            target_value_snapshot=target_decimal.quantize(Decimal("0.0001")),
            unit_snapshot=unit,
            completion_percentage=percentage.quantize(Decimal("0.001")),
        )

    def test_7_day_analytics_ignore_missing_days(self):
        today = date(2026, 12, 6)
        self.create_progress(date(2026, 12, 1), "3")
        self.create_progress(date(2026, 12, 2), "5")
        self.create_progress(date(2026, 12, 4), "0")
        self.create_progress(today, "7")

        analytics = calculate_goal_analytics(
            user=self.user,
            task=self.task,
            period="7",
            today=today,
        )

        self.assertEqual(analytics["total_actual"], "15.0000")
        self.assertEqual(analytics["average_actual"], "3.7500")
        self.assertEqual(analytics["logged_days"], 4)
        self.assertEqual(analytics["achieved_days"], 2)
        self.assertEqual(analytics["elapsed_days"], 7)
        self.assertEqual(analytics["consistency"], "57.143")
        self.assertEqual(
            analytics["today_status"],
            "achieved",
        )

    def test_missing_day_is_not_achieved_or_zero(self):
        today = date(2026, 12, 6)
        analytics = calculate_goal_analytics(
            user=self.user,
            task=self.task,
            period="7",
            today=today,
        )

        today_trend = analytics["trend"][-1]
        self.assertEqual(today_trend["status"], "not_logged")
        self.assertIsNone(today_trend["actual"])
        self.assertEqual(analytics["logged_days"], 0)
        self.assertEqual(analytics["achieved_days"], 0)

    def test_explicit_zero_is_distinct_from_missing(self):
        today = date(2026, 12, 6)
        self.create_progress(today, "0")
        analytics = calculate_goal_analytics(
            user=self.user,
            task=self.task,
            period="7",
            today=today,
        )

        self.assertEqual(analytics["today_status"], "zero")
        self.assertEqual(analytics["today_actual"], "0.0000")
        self.assertEqual(analytics["logged_days"], 1)

    def test_historical_snapshot_is_used_in_trend(self):
        today = date(2026, 12, 6)
        self.create_progress(
            date(2026, 12, 5),
            "7",
            target="7",
            unit="km",
        )
        analytics = calculate_goal_analytics(
            user=self.user,
            task=self.task,
            period="7",
            today=today,
        )

        snapshot_row = analytics["trend"][-2]
        self.assertEqual(snapshot_row["actual"], "7.0000")
        self.assertEqual(snapshot_row["target"], "7.0000")
        self.assertEqual(snapshot_row["percentage"], "100.000")

    def test_best_performing_day_is_highest_percentage(self):
        today = date(2026, 12, 6)
        self.create_progress(date(2026, 12, 1), "3")
        self.create_progress(date(2026, 12, 2), "7")
        self.create_progress(today, "5")

        analytics = calculate_goal_analytics(
            user=self.user,
            task=self.task,
            period="7",
            today=today,
        )

        self.assertEqual(
            analytics["best_day"]["date"],
            "2026-12-02",
        )
        self.assertEqual(
            analytics["best_day"]["percentage"],
            "140.000",
        )

    def test_cross_user_goal_data_is_rejected(self):
        response = self.client.get(
            reverse(
                "django-goal-analytics-data",
                args=[self.other_task.pk],
            )
        )
        self.assertEqual(response.status_code, 404)

    def test_goal_analytics_page_is_owner_filtered(self):
        response = self.client.get(reverse("django-goal-analytics"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Walking")
        self.assertNotContains(response, "Reading")
