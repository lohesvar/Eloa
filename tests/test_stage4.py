from django.db import connection
from django.test import TransactionTestCase
from django.urls import reverse
from werkzeug.security import generate_password_hash

from accounts.models import LegacyUser
from tasks.models import DailyGoalProgress, Task


class Stage4DailyTaskUITest(TransactionTestCase):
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
            id=811,
            username="stage4-user",
            password=generate_password_hash("stage4-password"),
        )
        self.measurable = Task.objects.create(
            id=911,
            user=self.user,
            title="Walking",
            category="daily",
            priority="medium",
            status="pending",
            is_measurable=True,
            target_value=5.0,
            actual_value=3.0,
            unit="km",
        )
        self.regular = Task.objects.create(
            id=912,
            user=self.user,
            title="Clean the room",
            category="daily",
            priority="medium",
            status="pending",
            is_measurable=False,
            actual_value=None,
        )
        self.client.force_login(self.user)

    def test_django_task_board_renders_measurable_and_regular_tasks(self):
        response = self.client.get(reverse("django-task-board"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Walking")
        self.assertContains(response, "Clean the room")
        self.assertContains(response, "measurable-task-checkbox")
        self.assertContains(response, "regular-task-checkbox")
        self.assertContains(response, "Daily quantity")

    def test_board_creation_ui_does_not_show_creation_actual_value(self):
        response = self.client.get(reverse("django-task-board"))

        content = response.content.decode()
        self.assertNotIn('id="task-creation-actual"', content)
        self.assertNotIn("actual_value", content)
        self.assertContains(response, "Enter today's progress")

    def test_regular_task_checkbox_toggle_stays_normal(self):
        response = self.client.post(
            reverse("django-task-toggle", args=[self.regular.pk])
        )

        self.assertEqual(response.status_code, 200)
        self.regular.refresh_from_db()
        self.assertEqual(self.regular.status, "completed")

    def test_measurable_task_toggle_endpoint_requires_progress_dialog(self):
        response = self.client.post(
            reverse("django-task-toggle", args=[self.measurable.pk])
        )

        self.assertEqual(response.status_code, 400)
        self.measurable.refresh_from_db()
        self.assertEqual(self.measurable.status, "pending")
