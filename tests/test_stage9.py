import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase


class Stage9DeploymentPreparationTest(SimpleTestCase):
    def test_active_vercel_config_remains_flask_fallback(self):
        root = Path(__file__).resolve().parent.parent
        vercel = (root / "vercel.json").read_text(encoding="utf-8")
        django_config = (root / "vercel.django.json").read_text(
            encoding="utf-8"
        )

        self.assertIn("/api/index", vercel)
        self.assertNotIn("django_index", vercel)
        self.assertIn("/api/django_index", django_config)

    def test_django_handler_is_separate_and_inactive(self):
        root = Path(__file__).resolve().parent.parent
        handler = (root / "api" / "django_index.py").read_text(
            encoding="utf-8"
        )

        self.assertIn("eloa.settings.production", handler)
        self.assertIn("get_wsgi_application", handler)

    def test_production_deployment_check_with_explicit_config_passes(self):
        env = os.environ.copy()
        env["DJANGO_SETTINGS_MODULE"] = "eloa.settings.production"
        env["DJANGO_SECRET_KEY"] = "stage9-explicit-placeholder-secret"
        env["DATABASE_URL"] = (
            "postgresql://stage9_user:stage9_password"
            "@stage9.invalid:5432/stage9_database"
        )
        env["DJANGO_ALLOWED_HOSTS"] = "example.test"

        result = subprocess.run(
            [
                sys.executable,
                "manage.py",
                "check",
                "--deploy",
                "--settings=eloa.settings.production",
            ],
            cwd=os.getcwd(),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(result.returncode, 0, result.stderr)

    def test_deployment_plan_documents_backup_and_rollback(self):
        root = Path(__file__).resolve().parent.parent
        plan = (root / "DEPLOYMENT_PLAN.md").read_text(encoding="utf-8")

        self.assertIn("verified backup", plan)
        self.assertIn("Rollback Plan", plan)
        self.assertIn("No migration or production replacement occurs", plan)
        self.assertIn("No migration or production replacement occurs", plan)
