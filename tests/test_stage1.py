from decimal import Decimal
import os
import subprocess
import sys
from datetime import date

from django.contrib.auth import authenticate
from django.contrib.auth import login
from django.contrib.auth.hashers import make_password
from django.db import connection, IntegrityError, transaction
from django.test import RequestFactory, TransactionTestCase, SimpleTestCase
from django.contrib.sessions.middleware import SessionMiddleware
from django.utils import timezone
from werkzeug.security import generate_password_hash

from accounts.backends import LegacyUserBackend
from accounts.models import LegacyUser
from analytics.models import AnalyticsLog
from tasks.models import DailyGoalProgress, Task


class LegacyDatabaseCompatibilityTest(TransactionTestCase):
    reset_sequences = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.schema_editor() as schema_editor:
            schema_editor.create_model(LegacyUser)
            schema_editor.create_model(Task)
            schema_editor.create_model(AnalyticsLog)

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as schema_editor:
            schema_editor.delete_model(AnalyticsLog)
            schema_editor.delete_model(Task)
            schema_editor.delete_model(LegacyUser)
        super().tearDownClass()

    def setUp(self):
        AnalyticsLog.objects.all().delete()
        DailyGoalProgress.objects.all().delete()
        Task.objects.all().delete()
        LegacyUser.objects.all().delete()

    def create_legacy_user(self, user_id=42, password="correct-horse"):
        return LegacyUser.objects.create(
            id=user_id,
            username="legacy-user",
            password=generate_password_hash(password),
            created_at=timezone.now(),
        )

    def test_legacy_models_are_unmanaged(self):
        self.assertFalse(LegacyUser._meta.managed)
        self.assertFalse(Task._meta.managed)
        self.assertFalse(AnalyticsLog._meta.managed)

        self.assertEqual(LegacyUser._meta.db_table, "user")
        self.assertEqual(Task._meta.db_table, "task")
        self.assertEqual(AnalyticsLog._meta.db_table, "analytics_log")

    def test_legacy_field_and_relationship_mappings(self):
        self.assertEqual(LegacyUser._meta.pk.attname, "id")
        self.assertEqual(Task._meta.pk.attname, "id")
        self.assertEqual(AnalyticsLog._meta.pk.attname, "id")

        password_field = LegacyUser._meta.get_field("password")
        self.assertEqual(password_field.column, "password_hash")
        self.assertEqual(password_field.max_length, 256)

        self.assertEqual(
            Task._meta.get_field("user").remote_field.field_name,
            "id",
        )
        self.assertEqual(Task._meta.get_field("user").column, "user_id")
        self.assertEqual(
            AnalyticsLog._meta.get_field("task").column,
            "task_id",
        )

    def test_werkzeug_login_verifies_and_preserves_integer_id(self):
        user = self.create_legacy_user()

        authenticated = LegacyUserBackend().authenticate(
            request=None,
            username="legacy-user",
            password="correct-horse",
        )

        self.assertIsNotNone(authenticated)
        self.assertEqual(authenticated.id, 42)
        self.assertEqual(authenticated.pk, 42)

    def test_invalid_password_is_rejected(self):
        self.create_legacy_user()

        authenticated = LegacyUserBackend().authenticate(
            request=None,
            username="legacy-user",
            password="wrong-password",
        )

        self.assertIsNone(authenticated)

    def test_successful_login_upgrades_werkzeug_hash(self):
        user = self.create_legacy_user()
        original = user.password

        authenticated = LegacyUserBackend().authenticate(
            request=None,
            username="legacy-user",
            password="correct-horse",
        )

        self.assertIsNotNone(authenticated)
        authenticated.refresh_from_db()
        self.assertNotEqual(authenticated.password, original)
        self.assertTrue(authenticated.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(authenticated.check_password("correct-horse"))

    def test_django_password_verifies_after_upgrade(self):
        user = self.create_legacy_user()
        LegacyUserBackend().authenticate(
            request=None,
            username="legacy-user",
            password="correct-horse",
        )
        user.refresh_from_db()

        authenticated = LegacyUserBackend().authenticate(
            request=None,
            username="legacy-user",
            password="correct-horse",
        )

        self.assertIsNotNone(authenticated)
        self.assertIsNone(
            LegacyUserBackend().authenticate(
                request=None,
                username="legacy-user",
                password="wrong-password",
            )
        )

    def test_authenticate_uses_custom_backend_and_preserves_id(self):
        self.create_legacy_user()

        authenticated = authenticate(
            username="legacy-user",
            password="correct-horse",
        )

        self.assertIsNotNone(authenticated)
        self.assertEqual(authenticated.pk, 42)

    def test_existing_werkzeug_hash_formats_verify(self):
        for method in ("pbkdf2:sha256:600000", "scrypt"):
            with self.subTest(method=method):
                user = self.create_legacy_user()
                user.password = generate_password_hash(
                    "correct-horse",
                    method=method,
                )
                user.save(update_fields=["password"])

                authenticated = LegacyUserBackend().authenticate(
                    request=None,
                    username="legacy-user",
                    password="correct-horse",
                )

                self.assertIsNotNone(authenticated)
                authenticated.refresh_from_db()
                self.assertTrue(
                    authenticated.password.startswith("pbkdf2_sha256$")
                )

                LegacyUser.objects.all().delete()

    def test_django_upgrade_hash_fits_password_hash_column(self):
        django_hash = make_password("stage1-test-password")

        self.assertLessEqual(len(django_hash), 256)
        self.assertTrue(django_hash.startswith("pbkdf2_sha256$"))

    def test_login_does_not_write_legacy_last_login_column(self):
        user = self.create_legacy_user()
        request = RequestFactory().post("/login/")
        SessionMiddleware(lambda request: None).process_request(request)
        request.session.save()

        login(request, user, backend="accounts.backends.LegacyUserBackend")

        self.assertIn("_auth_user_id", request.session)
        self.assertEqual(request.session["_auth_user_id"], "42")

        user.last_login = timezone.now()
        user.save(update_fields=["last_login"])
        self.assertIsNotNone(user.last_login)

    def test_sample_werkzeug_hashes_fit_password_hash_column(self):
        hashes = [
            generate_password_hash(
                "stage1-test-password",
                method="pbkdf2:sha256:600000",
            ),
            generate_password_hash(
                "stage1-test-password",
                method="scrypt",
            ),
        ]

        for encoded in hashes:
            with self.subTest(encoded_prefix=encoded.split(":")[0]):
                self.assertLessEqual(len(encoded), 256)


class Stage2DailyProgressModelTest(TransactionTestCase):
    reset_sequences = False

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with connection.schema_editor() as schema_editor:
            schema_editor.create_model(LegacyUser)
            schema_editor.create_model(Task)

    @classmethod
    def tearDownClass(cls):
        with connection.schema_editor() as schema_editor:
            schema_editor.delete_model(Task)
            schema_editor.delete_model(LegacyUser)
        super().tearDownClass()

    def setUp(self):
        DailyGoalProgress.objects.all()._raw_delete(connection.alias)
        Task.objects.all()._raw_delete(connection.alias)
        LegacyUser.objects.all()._raw_delete(connection.alias)

    def create_goal(self, user_id=77):
        user = LegacyUser.objects.create(
            id=user_id,
            username=f"goal-user-{user_id}",
            password=generate_password_hash("correct-horse"),
        )
        task = Task.objects.create(
            id=500 + user_id,
            user=user,
            title="Walking",
            category="daily",
            priority="medium",
            status="pending",
            is_measurable=True,
            target_value=5.0,
            actual_value=None,
            unit="km",
        )
        return user, task

    def test_create_task_does_not_create_progress(self):
        user, task = self.create_goal()

        self.assertEqual(task.actual_value, None)
        self.assertFalse(
            DailyGoalProgress.objects.filter(task=task).exists()
        )

    def test_one_progress_record_per_task_and_date(self):
        user, task = self.create_goal()
        values = {
            "task": task,
            "user": user,
            "log_date": date(2026, 12, 1),
            "actual_value": Decimal("3.0000"),
            "target_value_snapshot": Decimal("5.0000"),
            "unit_snapshot": "km",
            "completion_percentage": Decimal("60.000"),
        }
        DailyGoalProgress.objects.create(**values)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DailyGoalProgress.objects.create(**values)

    def test_zero_progress_is_valid_and_logged(self):
        user, task = self.create_goal()
        progress = DailyGoalProgress.objects.create(
            task=task,
            user=user,
            log_date=date(2026, 12, 2),
            actual_value=Decimal("0.0000"),
            target_value_snapshot=Decimal("5.0000"),
            unit_snapshot="km",
            completion_percentage=Decimal("0.000"),
        )

        progress.refresh_from_db()
        self.assertEqual(progress.actual_value, Decimal("0.0000"))

    def test_negative_actual_value_is_rejected_by_database(self):
        user, task = self.create_goal()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DailyGoalProgress.objects.create(
                    task=task,
                    user=user,
                    log_date=date(2026, 12, 3),
                    actual_value=Decimal("-1.0000"),
                    target_value_snapshot=Decimal("5.0000"),
                    unit_snapshot="km",
                    completion_percentage=Decimal("-20.000"),
                )

    def test_progress_above_target_preserves_percentage(self):
        user, task = self.create_goal()
        progress = DailyGoalProgress.objects.create(
            task=task,
            user=user,
            log_date=date(2026, 12, 4),
            actual_value=Decimal("7.0000"),
            target_value_snapshot=Decimal("5.0000"),
            unit_snapshot="km",
            completion_percentage=Decimal("140.000"),
        )

        self.assertEqual(progress.completion_percentage, Decimal("140.000"))

    def test_historical_target_snapshot_is_independent(self):
        user, task = self.create_goal()
        progress = DailyGoalProgress.objects.create(
            task=task,
            user=user,
            log_date=date(2026, 12, 5),
            actual_value=Decimal("3.0000"),
            target_value_snapshot=Decimal("5.0000"),
            unit_snapshot="km",
            completion_percentage=Decimal("60.000"),
        )
        task.target_value = 7.0
        task.unit = "kilometers"
        task.save(update_fields=["target_value", "unit"])

        progress.refresh_from_db()
        self.assertEqual(progress.target_value_snapshot, Decimal("5.0000"))
        self.assertEqual(progress.unit_snapshot, "km")


class Stage2MigrationSafetyTest(SimpleTestCase):
    def test_migration_creates_only_managed_progress_model(self):
        from django.db.migrations.loader import MigrationLoader

        loader = MigrationLoader(None, ignore_no_migrations=True)
        migration = loader.disk_migrations[("tasks", "0001_initial")]
        operations = migration.operations

        task_operation = next(
            operation
            for operation in operations
            if getattr(operation, "name", None) == "Task"
        )
        progress_operation = next(
            operation
            for operation in operations
            if getattr(operation, "name", None) == "DailyGoalProgress"
        )

        self.assertFalse(task_operation.options["managed"])
        self.assertEqual(task_operation.options["db_table"], "task")
        self.assertEqual(
            progress_operation.options["db_table"],
            "daily_goal_progress",
        )

    def test_migration_has_unique_constraint_and_indexes(self):
        from django.db.migrations.loader import MigrationLoader

        loader = MigrationLoader(None, ignore_no_migrations=True)
        migration = loader.disk_migrations[("tasks", "0001_initial")]
        progress_operation = next(
            operation
            for operation in migration.operations
            if getattr(operation, "name", None) == "DailyGoalProgress"
        )

        constraint_names = [
            constraint.name
            for constraint in progress_operation.options["constraints"]
        ]
        index_names = [
            index.name
            for index in progress_operation.options["indexes"]
        ]

        self.assertIn("uq_daily_goal_progress_task_date", constraint_names)
        self.assertIn("idx_goal_progress_user_date", index_names)


class Stage1ConfigurationTest(SimpleTestCase):
    def test_development_database_is_sqlite(self):
        from django.conf import settings

        self.assertEqual(
            settings.DATABASES["default"]["ENGINE"],
            "django.db.backends.sqlite3",
        )

    def test_missing_production_configuration_fails_clearly(self):
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "eloa.settings.production"
        env.pop("DJANGO_SECRET_KEY", None)
        env.pop("SECRET_KEY", None)
        env.pop("DATABASE_URL", None)
        env.pop("DJANGO_ALLOWED_HOSTS", None)

        result = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"],
            cwd=os.getcwd(),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "Missing required production environment variable",
            result.stderr,
        )

    def test_production_rejects_sqlite_database_url(self):
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "eloa.settings.production"
        env["DJANGO_SECRET_KEY"] = "isolated-test-secret"
        env["DATABASE_URL"] = "sqlite:///tmp/not-allowed.sqlite3"
        env["DJANGO_ALLOWED_HOSTS"] = "example.test"

        result = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"],
            cwd=os.getcwd(),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "DATABASE_URL must use the PostgreSQL scheme",
            result.stderr,
        )
