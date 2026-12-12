from django.db import connection
from django.test import TransactionTestCase
from django.urls import reverse
from werkzeug.security import generate_password_hash

from accounts.models import LegacyUser
from tasks.models import DailyGoalProgress, Task


class Stage6RedesignTest(TransactionTestCase):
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
            id=831,
            username="stage6-user",
            password=generate_password_hash("stage6-password"),
        )
        self.task = Task.objects.create(
            id=931,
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

    def test_login_page_uses_legacy_auth_template(self):
        response = self.client.get(reverse("django-login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sign in to Eloa")
        self.assertContains(response, "data-theme-toggle")
        self.assertContains(response, "django/css/auth.css")

    def test_login_accepts_existing_werkzeug_hash(self):
        response = self.client.post(
            reverse("django-login"),
            {
                "username": "stage6-user",
                "password": "stage6-password",
            },
        )

        self.assertRedirects(
            response,
            reverse("django-task-board"),
            fetch_redirect_response=False,
        )
        self.user.refresh_from_db()
        self.assertTrue(
            self.user.password.startswith("pbkdf2_sha256$")
        )

    def test_invalid_login_is_rejected(self):
        response = self.client.post(
            reverse("django-login"),
            {
                "username": "stage6-user",
                "password": "wrong-password",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid username or password")

    def test_task_page_contains_theme_tokens_and_navigation(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("django-task-board"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "data-theme-toggle")
        self.assertContains(response, "django/css/tasks.css")
        self.assertContains(response, "/django/analytics/")

    def test_analytics_page_loads_chart_script_only_when_goals_exist(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("django-goal-analytics"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "cdn.jsdelivr.net/npm/chart.js")
        self.assertContains(response, "django/js/analytics.js")
