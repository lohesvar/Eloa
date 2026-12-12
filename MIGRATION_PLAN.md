# Eloa Flask-to-Django Migration Plan

## Status

- Migration branch: `django-migration`
- Preparation phase only
- Existing Flask application retained
- No production database migration executed
- No SQL executed against Supabase
- No production environment variables changed
- No deployment or application functionality changes made

## Existing Working-Tree State

Before the branch was created, the working tree was dirty:

- Modified: `api/index.py`
- Modified: `package-lock.json`
- Modified: `package.json`
- Modified: `vercel.json`
- Untracked: `.agents/`
- Untracked: `.vscode/`
- Untracked: `skills-lock.json`

The branch was created with `git switch -c django-migration`. These files remain unchanged and were not reset, stashed, deleted, or overwritten.

## 1. Confirmed Repository Architecture

The existing application is a Flask application:

- Entry point: `app.py`
- SQLAlchemy models: `models.py`
- Configuration: `config.py`
- Jinja templates: `templates/`
- Static assets: `static/`
- Flask test coverage: `test_app.py`
- Database validation scripts: `validate_app.py`, `test_supabase_conn.py`
- Supabase migration script: `migrate_to_supabase.py`
- Vercel handler: `api/index.py`
- Vercel rewrite configuration: `vercel.json`

The application uses Flask-SQLAlchemy and Flask-Login. It stores its session in Flask cookies and retrieves task and analytics records through SQLAlchemy.

## 2. Existing PostgreSQL Schema

The following schema information is derived from the repository source and the supplied schema contract. A live database inspection was not performed because this preparation phase explicitly prohibits SQL against production. PostgreSQL defaults, nullability beyond the source declarations, indexes, sequences, check constraints, and exact foreign-key actions must therefore be confirmed against Supabase after approval, using read-only inspection only.

### Table: `user`

| Column | Source type | Nullable | Primary/unique key |
|---|---|---|---|
| `id` | PostgreSQL integer | No | Primary key |
| `username` | `varchar(80)` | No | Unique |
| `password_hash` | `varchar(256)` | No | No |
| `created_at` | Timestamp without timezone in source mapping | Yes in SQLAlchemy declaration unless assigned | No |

SQLAlchemy source:

```python
id = db.Column(db.Integer, primary_key=True)
username = db.Column(db.String(80), unique=True, nullable=False, index=True)
password_hash = db.Column(db.String(256), nullable=False)
created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
```

Relationships declared in source:

- `user.tasks` is a one-to-many relationship to `task`
- `user.analytics_logs` is a one-to-many relationship to `analytics_log`
- Python relationships use `cascade='all, delete-orphan'`

The actual database-level foreign-key definitions and cascade actions are not confirmed from source alone.

### Table: `task`

| Column | Source type | Nullable | Key/reference |
|---|---|---|---|
| `id` | PostgreSQL integer | No | Primary key |
| `user_id` | PostgreSQL integer | No | Foreign key to `user.id` |
| `title` | `varchar(250)` | No | No |
| `description` | Text | Yes | No |
| `category` | `varchar(20)` | No | No |
| `priority` | `varchar(10)` | No | No |
| `status` | `varchar(20)` | No | No |
| `due_date` | Date | Yes | No |
| `created_at` | Timestamp without timezone in source mapping | Yes in SQLAlchemy declaration unless assigned | No |
| `completed_at` | Timestamp without timezone in source mapping | Yes | No |
| `is_measurable` | Boolean | Yes in SQLAlchemy declaration unless defaulted | No |
| `target_value` | Double precision | Yes | No |
| `actual_value` | Double precision | Yes | No |
| `unit` | `varchar(50)` | Yes | No |
| `progress_assessment` | `varchar(30)` | Yes | No |
| `notes` | Text | Yes | No |

SQLAlchemy foreign key:

```python
user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
```

Expected relationship:

- Many tasks belong to one user
- `Task.user_id` points to `User.id`

The supplied schema contract defines a numeric task target and actual value as double precision. The Django legacy mapping must remain `FloatField` unless live schema inspection shows a different PostgreSQL type.

### Table: `analytics_log`

| Column | Source type | Nullable | Key/reference |
|---|---|---|---|
| `id` | PostgreSQL integer | No | Primary key |
| `user_id` | PostgreSQL integer | No | Foreign key to `user.id` |
| `task_id` | PostgreSQL integer | Yes | Foreign key to `task.id`, source requests `ON DELETE SET NULL` |
| `log_date` | Date | No | No |
| `category` | `varchar(20)` | No | No |
| `performance_percentage` | Double precision | No | No |
| `status` | `varchar(20)` | No | No |
| `created_at` | Timestamp without timezone in source mapping | Yes in SQLAlchemy declaration unless assigned | No |

SQLAlchemy source relationships:

```python
user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
task_id = db.Column(db.Integer, db.ForeignKey('task.id', ondelete='SET NULL'), nullable=True)
```

Expected relationship:

- Many analytics rows belong to one user
- Many analytics rows may belong to one task
- Task deletion should preserve analytics rows, if the live foreign-key action matches the source model

Live constraints and database-level cascade behavior must be verified before migration implementation.

## 3. Existing Password Hash Format

The source creates passwords with Werkzeug:

```python
from werkzeug.security import generate_password_hash, check_password_hash

generate_password_hash(password)
check_password_hash(self.password_hash, password)
```

The stored value is an encoded Werkzeug password hash in `user.password_hash`. Werkzeug hash prefixes depend on the library and environment used to create the value. Common formats include `scrypt:<parameters>...` and `pbkdf2:sha256:<iterations>...`, but this plan does not assume which format existing users use.

Verification in Django must be performed by Werkzeug's `check_password_hash`, not by comparing password strings or assuming a particular hash prefix.

Only the following upgrade behavior is planned:

1. Look up the legacy user by username or a stable unique identifier.
2. Verify the plaintext candidate using `check_password_hash(user.password_hash, password)`.
3. If it succeeds, set the Django password field to `make_password(password)`.
4. Store the Django format as `pbkdf2_sha256` or Django's configured algorithm.
5. Commit the upgrade only after successful verification.
6. If Werkzeug verification fails, do not change the stored hash.

No existing password reset or plaintext password storage is permitted.

## 4. Proposed Django Project Structure

The Flask application will remain present during migration.

```text
manage.py
eloa/
  settings/
    base.py
    development.py
    production.py
  urls.py
  wsgi.py
  asgi.py
accounts/
  backends.py
  forms.py
  urls.py
  views.py
tasks/
  models.py
  forms.py
  views.py
  urls.py
  services.py
analytics/
  models.py
  services.py
  views.py
  urls.py
  tests/
templates/
static/
django_migrations/
tests/
```

Django settings will use environment variables for database configuration and secrets. The Supabase project reference and database URL will not be added to source control.

## 5. Initial Django Legacy Models

The existing tables will be mapped as unmanaged Django models first:

```python
class User(models.Model):
    id = models.IntegerField(primary_key=True)
    username = models.CharField(max_length=80, unique=True)
    password_hash = models.CharField(max_length=256)
    created_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = "user"
```

For Django authentication, a custom user or compatibility user model must be evaluated against the live schema before implementation. The initial model must preserve integer IDs and the existing `password_hash` column. It must not subclass a standard Django user model in a way that causes Django to alter or create tables.

Exact model:

```python
class Task(models.Model):
    id = models.IntegerField(primary_key=True)
    user = models.ForeignKey(
        User,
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
```

```python
class AnalyticsLog(models.Model):
    id = models.IntegerField(primary_key=True)
    user = models.ForeignKey(
        User,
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
```

No model in this stage may call `migrate`, `flush`, `delete`, `truncate`, or `db_table` replacement operations.

## 6. New Daily Progress Table

New table name: `daily_goal_progress`

| Column | Django field | PostgreSQL type | Constraints |
|---|---|---|---|
| `id` | `BigAutoField` or live-approved sequence type | PostgreSQL bigint identity/serial, final type to match migration backend | Primary key |
| `task_id` | `ForeignKey(Task, db_column="task_id", on_delete=CASCADE, related_name="daily_progress")` | Integer, referencing `task.id` | Not null |
| `user_id` | `ForeignKey(User, db_column="user_id", on_delete=CASCADE, related_name="daily_goal_progress")` | Integer, referencing `user.id` | Not null |
| `log_date` | `DateField` | Date | Not null |
| `actual_value` | `DecimalField(max_digits=12, decimal_places=4)` | Numeric(12,4) | Not null, application and database validation for zero or greater |
| `target_value_snapshot` | `DecimalField(max_digits=12, decimal_places=4)` | Numeric(12,4) | Not null, positive |
| `unit_snapshot` | `CharField(max_length=50)` | Varchar(50) | Not null, nonblank |
| `completion_percentage` | `DecimalField(max_digits=7, decimal_places=3)` | Numeric(7,3) | Computed and stored at write time, zero or greater |
| `notes` | `TextField` | Text | Nullable |
| `created_at` | `DateTimeField(auto_now_add=True)` | Timestamp with timezone in PostgreSQL best practice | Not null |
| `updated_at` | `DateTimeField(auto_now=True)` | Timestamp with timezone in PostgreSQL best practice | Not null |

Django model constraints:

```python
constraints = [
    models.UniqueConstraint(
        fields=("task_id", "log_date"),
        name="uq_daily_goal_progress_task_date",
    ),
    models.CheckConstraint(
        condition=Q(actual_value__gte=0),
        name="ck_daily_goal_progress_actual_nonnegative",
    ),
    models.CheckConstraint(
        condition=Q(target_value_snapshot__gt=0),
        name="ck_daily_goal_progress_target_positive",
    ),
]
```

Additional indexes:

- `(task_id, log_date)` is supplied by the unique constraint and should serve range queries by task/date.
- `(user_id, log_date)` for ownership and analytics filtering.
- `(task_id, log_date, actual_value)` only if live query plans justify it.

The migration will create only `daily_goal_progress` and its indexes/constraints. It will not modify or recreate `user`, `task`, or `analytics_log`.

## 7. Daily Progress Write Semantics

- Progress is one record per `(task_id, log_date)`.
- Save today's progress uses `update_or_create`, protected by the database unique constraint.
- Concurrent submissions will be handled by a PostgreSQL/ORM-safe uniqueness conflict path.
- Zero is a valid stored value.
- Yesterday's progress is never touched by a today's-progress request.
- Editing a record changes only that specific date.
- Missing dates are represented by absence of a row, not by a fabricated zero row.
- Zero progress is represented by an existing row with `actual_value=0`.
- An entry not present for a date is `not logged`.
- Completion percentage is `min?` or raw percentage? The default displayed card can cap visual progress at 100%, while stored achievement percentage preserves the exact ratio. If requested future behavior differs, this must be approved separately.

Actual percentage:

```text
completion_percentage = actual_value / target_value_snapshot * 100
```

Decimal arithmetic must be used for all values and calculations.

## 8. Daily Goal Analytics

Analytics are task-specific and ownership-filtered.

Supported periods:

- 7 days
- 30 days
- 90 days
- All time

The period end is today. The 7-day option contains today and the six preceding calendar dates. The 30-day and 90-day options follow the same inclusive calendar-day rule.

For each goal:

1. Daily target: `task.target_value` or that date's snapshot if historical target changes need to be preserved.
2. Today's actual: row matching `(task_id, today)`, or `None` if not logged.
3. Today's achievement: today's actual divided by today's target, multiplied by 100. `None` means not logged.
4. Total actual: sum of `actual_value` for logged rows in the selected period.
5. Average daily progress: sum of logged actual values divided by the number of logged dates, not by every calendar date.
6. Logged days: count of progress rows in the period.
7. Target achieved: count of rows whose actual value is greater than or equal to their target snapshot.
8. Weekly/monthly target: target multiplied by each calendar day in the selected period, or the sum of daily target snapshots if target changes are included.
9. Consistency: number of logged dates divided by number of elapsed calendar days in the period. For a 7-day period, the denominator is 7. Missing and future dates are excluded.
10. Best-performing day: row with the highest achievement percentage in the period. Ties return the earliest date deterministically.
11. Trend: ordered date/actual/target/percentage records, with missing dates clearly represented as not logged.

Mathematical rules:

- Do not divide by zero.
- Do not treat missing progress as zero in averages or achievement counts.
- Zero progress may be included in averages because it is a logged row.
- A missing date is not a target-achieved day.
- A row with `actual_value >= target_value_snapshot` counts as achieved.
- Partial achievement is `0 < actual < target`.
- Zero achievement is `actual == 0`.
- Not logged is no row.
- Percentage may exceed 100 but visual progress should be capped at 100.

PostgreSQL aggregation is preferred for sums, counts, averages, and latest/today rows. Django should not load all historical progress records into Python unless chart output requires a bounded date series.

Chart data:

- Actual versus target by day
- Achievement percentage over time
- Weekly or monthly totals
- Missing dates have no numeric chart bar and must be labelled or represented separately

Chart.js will be loaded only on the analytics page.

## 9. Authentication and Authorization Design

A custom Django authentication backend will:

1. Look up `User` by username.
2. Call Werkzeug `check_password_hash` for legacy hashes.
3. Call Django `check_password` for hashes already upgraded to Django format.
4. Upgrade valid Werkzeug hashes after successful login using Django's `make_password`.
5. Never expose or log the supplied password.

Existing Flask password compatibility must be tested using known Werkzeug test vectors.

Every task endpoint:

- Filters tasks using `user_id=request.user.id`
- Uses `get_object_or_404` with both object ID and owner
- Rejects cross-user edit, delete, toggle, and progress operations

Every progress endpoint:

- Resolves the task through the authenticated user's ownership
- Stores `user_id` independently for authorization and auditing
- Uses the same-owner task constraint
- Rejects mismatched task/user combinations

Analytics endpoints and services:

- Start from rows filtered by `user_id`
- Cross-check task ownership even when a task ID is supplied
- Never accept a foreign user ID for query ownership

## 10. Security Changes

Remove plain-text password behavior:

- Remove the signup append operation in the Flask application once Django replacement is approved.
- Remove plain-text logging from `init_db.py`.
- Delete or sanitize `registered_users.md` only with explicit approval. It is a credential artifact and must not be copied into Django migrations or committed.
- Never print passwords, password hashes, database URLs, or raw exception strings.

Django security settings:

- Enable and validate CSRF for forms and state-changing JavaScript requests.
- Use Django sessions.
- Set `SESSION_COOKIE_HTTPONLY=True`.
- Set `SESSION_COOKIE_SAMESITE='Lax'`.
- Set `SESSION_COOKIE_SECURE=True` in production.
- Set `CSRF_COOKIE_SECURE=True` in production.
- Set `SECURE_SSL_REDIRECT=True` in production if Vercel TLS terminates correctly.
- Set `SECRET_KEY` from environment only.
- Fail startup if required environment variables are absent.
- Add generic 400/403/404/500 responses without exception details.
- Log server-side exceptions only after credential redaction.
- Use Django form validation and decimal parsing.
- Add positive target validation and nonblank unit validation.

Supabase security:

- Use the existing pooler URL only through environment variables.
- Do not expose the service-role or secret key in browser code.
- Keep the application role separate from a superuser role.
- Add RLS only after confirming the application's database authentication model and actual user ID mapping.
- Any new progress table must have RLS or explicit least-privilege database controls before it is exposed through Supabase APIs.
- The Django application should use normal server-side PostgreSQL credentials and not the Supabase browser Auth API unless the architecture is explicitly changed.

## 11. Django/Vercel Deployment Plan

The existing `vercel.json` rewrite and `api/index.py` Flask handler cannot remain unchanged.

Planned deployment structure:

```json
{
  "builds": [
    {
      "src": "api/index.py",
      "use": "@vercel/python"
    }
  ],
  "routes": [
    {
      "src": "/(.*)",
      "dest": "api/index.py"
    }
  ]
}
```

This structure will be used only as a starting template and must be verified against current Vercel Python runtime support during implementation.

The Django handler will:

- Import `eloa.wsgi.application`
- Export a Vercel-compatible handler or WSGI application
- Normalize only the path header needed by Vercel
- Not contain production credentials

Static assets:

- Collect static assets during build with `collectstatic`
- Use Vercel static asset handling or `WhiteNoise` if it is proven necessary
- Avoid relying on `/tmp` for database state
- Prohibit SQLite fallback in production

Deployment prerequisites, to be approved before implementation:

- Django runtime support in `requirements.txt`
- `DJANGO_SETTINGS_MODULE`
- `SECRET_KEY`
- `DATABASE_URL`
- SSL mode and pooler configuration
- `ALLOWED_HOSTS`
- CSRF trusted origins
- `SECURE_*` production settings

Existing Flask production remains unchanged until Django passes all migration gates.

## 12. UI and Asset Plan

The redesign will use:

- Django templates
- Vanilla JavaScript
- New light forest-green/cream theme
- New dark dusty-purple/charcoal theme
- Local persisted theme preference
- Chart.js on analytics pages only
- A shared base stylesheet plus page-specific CSS

Performance requirements:

- No global loading of unrelated CSS
- No global loading of Chart.js
- No global loading of analytics JavaScript
- Load task JavaScript only on task/dashboard surfaces that need it
- Use template fragment caching only if later profiling proves benefit
- Use `select_related` for task/user joins
- Use `prefetch_related` for bounded related collections
- Paginate task and progress history lists
- Use database aggregation for analytics
- Avoid repeated task API loads during edit operations
- Avoid external font dependencies

## 13. Testing Strategy

Tests will use an isolated PostgreSQL or temporary database, never the production Supabase database.

Required tests:

- Existing Werkzeug password verification
- Django password upgrade after successful login
- Failed Werkzeug login without hash change
- Legacy user retrieval
- Legacy task retrieval
- Task creation and editing
- Regular task behavior
- Measurable task behavior
- Cross-user task retrieval
- Cross-user edit/delete/toggle
- Daily progress creation
- Today's progress update
- Duplicate `(task_id, log_date)` rejection
- Zero progress
- Yesterday progress preserved
- Missing progress date behavior
- Target achievement calculation
- 7-day analytics
- 30-day analytics
- 90-day analytics
- All-time analytics
- Best day
- Average, total, consistency, and target-achieved counts
- Missing days not counted as achieved
- Decimal arithmetic
- Unmanaged legacy model migration safety
- No-destroy migration checks

Migration testing:

- Run `makemigrations --check`
- Inspect migration SQL with `sqlmigrate` before execution
- Test migration against a database snapshot or disposable database
- Verify only `daily_goal_progress` is created
- Verify legacy tables and rows remain unchanged
- Verify primary keys and foreign keys remain intact
- Confirm migration rollback only removes the new progress table and its objects

The production database must not be used for destructive tests.

## 14. Database Backup and Rollback Plan

No backup or migration is to be run during this preparation phase.

Before implementation approval and before any approved migration:

1. Create a Supabase point-in-time backup or a verified logical backup containing the three existing tables and all sequences.
2. Export a read-only schema inventory: tables, columns, constraints, indexes, sequences, and foreign keys.
3. Record the migration name and generated SQL.
4. Run the migration only against a disposable database or snapshot.
5. Obtain explicit approval before applying it to production.

Rollback plan:

- If Django model mapping fails before production migration, no schema change is made.
- If the additive progress migration is applied and needs rollback, reverse it through the approved migration only.
- Rollback must drop or reverse only `daily_goal_progress`, including its indexes and constraints.
- Rollback must not drop, truncate, rename, or alter `user`, `task`, or `analytics_log`.
- Existing Flask remains available as the production fallback.
- Preserve the Supabase backup until Django production behavior is approved and verified.

No migration or rollback will be performed in this preparation step.

## 15. Conflicts and Unresolved Questions

### Integer legacy primary keys

The existing `user`, `task`, and `analytics_log` tables use integer primary keys. Django can map these explicitly, but any custom Django authentication model must preserve integer IDs. It must not introduce new or substituted Django user IDs.

### Authentication model conflict

Django's standard `AbstractUser` normally uses a username and password field but may expect additional tables or migration ownership. It can be adapted carefully, but the existing `password_hash` column does not match Django's `password` field name. The implementation must map it deliberately or provide a compatibility authentication backend around an unmanaged user model.

### Legacy password field

The 256-character source field may not cover every future Django encoded hash length. Hash upgrades must be tested against the live/replica database and any produced hash length. This plan does not assume that changing the column is safe. Any column-length change would require separate approval and an additive/alter migration only after live schema inspection.

### Legacy table management

All existing models must use `managed = False`. Django migration autodetection must be configured to avoid attempting to create or alter these tables.

### Existing float values

The source uses PostgreSQL double precision for legacy task target and actual values. The new progress table will use `numeric`/Decimal for exact input. This is additive and does not require changing legacy float fields.

### Existing timestamps

The source uses SQLAlchemy `DateTime` and timezone-aware defaults at the application level. PostgreSQL timezone behavior must be confirmed. The new progress table may use timezone-aware timestamps, but implementation must not alter legacy timestamp columns.

### Live constraints not verified

The following remain unconfirmed:

- Exact live PostgreSQL column types
- Live nullability
- Live defaults
- Live foreign-key constraints
- Live foreign-key cascade actions
- Existing indexes and sequences
- RLS status
- Application database role privileges
- Whether `task` or `analytics_log` already has unexpected duplicate constraints

These must be resolved with read-only schema inspection and must not be guessed.

### Vercel compatibility

The existing Vercel handler is Flask-specific. Django support must use current Vercel Python runtime conventions and current Django ASGI/WSGI setup. The deployment configuration remains unchanged until implementation approval.

### Existing credential artifact

`registered_users.md` is an existing file containing plain-text passwords. It is currently ignored by Git, but it must be removed or sanitized with explicit approval and must never be copied into Django migrations or deployment assets.

## 16. Implementation Stages After Approval

1. Read-only schema verification against an approved snapshot or isolated database copy.
2. Create isolated Django settings and test database configuration.
3. Add Django dependencies and project structure.
4. Implement unmanaged legacy models.
5. Implement compatible authentication backend and Werkzeug upgrade.
6. Generate and review the additive progress migration.
7. Add progress creation/update/history endpoints and forms.
8. Add analytics service and goal-specific analytics page.
9. Add task management routes while retaining Flask behavior.
10. Apply the redesign and theme switcher.
11. Optimize CSS/JS loading and database queries.
12. Add tests and migration safety checks.
13. Prepare deployment configuration without deploying.
14. Run complete validation.
15. Obtain approval before any production migration or replacement.

## 17. Stage 1 Implementation Status

Stage 1 has been implemented on the existing `django-migration` branch.

### Actual files created

- `manage.py`
- `eloa/__init__.py`
- `eloa/asgi.py`
- `eloa/wsgi.py`
- `eloa/urls.py`
- `eloa/settings/__init__.py`
- `eloa/settings/base.py`
- `eloa/settings/development.py`
- `eloa/settings/test.py`
- `eloa/settings/production.py`
- `accounts/__init__.py`
- `accounts/apps.py`
- `accounts/models.py`
- `accounts/backends.py`
- `tasks/__init__.py`
- `tasks/apps.py`
- `tasks/models.py`
- `analytics/__init__.py`
- `analytics/apps.py`
- `analytics/models.py`
- `tests/__init__.py`
- `tests/test_stage1.py`
- `DATABASE_COMPATIBILITY_REPORT.md`

### Actual files modified

- `requirements.txt`: added Django dependency while retaining Flask dependencies.
- `.env.example`: documented Django secret, allowed-host, and existing database environment variables.
- `MIGRATION_PLAN.md`: updated with Stage 1 results and the daily-goal bug.

No existing Flask application, Vercel, package, or current uncommitted files were modified for this stage.

### Django foundation

Separate settings modules now exist:

- Development: isolated SQLite under `instance/eloa-django.sqlite3`
- Test: isolated in-memory SQLite
- Production: requires `DJANGO_SECRET_KEY` or `SECRET_KEY`, `DATABASE_URL`, and `DJANGO_ALLOWED_HOSTS`; rejects non-PostgreSQL database URLs

The development settings do not connect to or modify production Supabase.

The project has separate `accounts`, `tasks`, and `analytics` Django applications.

### Legacy model status

The following models are unmanaged:

- `accounts.LegacyUser`, mapped to `user`
- `tasks.Task`, mapped to `task`
- `analytics.AnalyticsLog`, mapped to `analytics_log`

The legacy integer primary keys and `user_id`/`task_id` relationships are mapped explicitly.

No migration modules are enabled for these three apps. An isolated Django migration check reported `No changes detected`.

### Authentication status

`accounts.backends.LegacyUserBackend`:

- Looks up `LegacyUser` by legacy username.
- Tries Django password verification first.
- Falls back to Werkzeug `check_password_hash`.
- Calls Django `set_password()` and saves only the `password` field after successful Werkzeug verification.
- Preserves the integer user ID.
- Rejects invalid passwords without changing the stored hash.

The legacy Django field is named `password` but is mapped to `password_hash` using `db_column`. The 256-character source field fits the selected Django PBKDF2 hash and measured sample Werkzeug hashes.

### Existing measurable-task bug

Source inspection found the bug in [app.py](/d:/Projects/To%20-do/app.py):

- `api_tasks()` stores both `target_value` and `actual_value` from the task creation payload.
- The measurable modal in [static/js/tasks.js](/d:/Projects/To%20-do/static/js/tasks.js) exposes `target_value` and `actual_value` as task fields.
- `api_task_detail()` can edit the task's `actual_value`.
- `api_toggle_task()` completes a measurable task and, if `actual_value` is `None`, sets it to `target_value`.
- If `actual_value` is already populated, checkbox completion reuses that creation-time or previously edited value.
- It also creates an `AnalyticsLog` for today using `Task.performance_percentage`, but that value is calculated from the task's stored total-like `actual_value`, not independent daily records.

Therefore, the existing implementation cannot represent Monday, Tuesday, and Wednesday as separate values. It can carry a single mutable `task.actual_value` and can incorrectly turn that value into today's completed amount.

### Required future behavior for later stages

This behavior is documented but not implemented in Stage 1:

1. Creating a measurable task establishes target and unit only.
2. A separate progress record is required for each task and date.
3. Progress controls must collect an actual quantity for the selected date.
4. Each date has independent actual progress.
5. Missing dates remain `Not logged`.
6. Explicit zero progress remains a logged zero entry.
7. Partial progress remains partial and does not complete the numerical goal.
8. Values above target remain possible and may display capped at 100%.
9. Previous dates can be edited without affecting other dates.
10. Historical target/unit snapshots must preserve the values in force on each progress date.
11. Task completion status remains separate from daily numerical achievement.
12. Checking a measurable task must not silently reuse `task.actual_value`.
13. The database uniqueness constraint must prevent duplicate task/date progress rows.
14. Analytics must aggregate daily progress records, never `task.actual_value`.

### Stage 1 test results

Executed commands:

```text
python manage.py check --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check
python manage.py test tests.test_stage1 --settings=eloa.settings.test -v 2
```

Results:

- Django system check: passed, no issues.
- Migration check: `No changes detected`.
- Stage 1 tests: 8 tests run, all passed.

Tests covered:

- Werkzeug verification
- Invalid password rejection
- Successful hash upgrade
- Existing integer ID preservation
- Django verification after upgrade
- Unmanaged legacy model mappings
- Legacy field and relationship mappings
- Missing production configuration failure
- Development SQLite isolation

No live Supabase database was connected to or queried.

### Remaining unresolved decisions

- Live PostgreSQL schema facts require read-only snapshot inspection.
- Django login/session integration has not yet been added.
- The exact live password hash format and live maximum stored length require read-only verification.
- Live indexes, constraints, sequences, RLS, defaults, and role permissions require verification.
- The custom progress table and migration remain for a later stage.
- UI redesign and task checkbox behavior remain unchanged until approval.

## 18. Stage 0 Audit Results

### Branch and Git state

- Active branch: `django-migration`
- `api/index.py` and `vercel.json` are staged and reflect pre-existing working-tree changes.
- `.env.example`, `package-lock.json`, `package.json`, and `requirements.txt` are unstaged.
- Stage 1 Django foundation files are untracked.
- No reset, stash, clean, or destructive checkout was used.

### Test package

The test package is correctly named `tests/__init__.py`. It was found and test discovery ran successfully.

### Password compatibility audit

The backend implementation was verified and the test suite now covers:

- Werkzeug PBKDF2 verification.
- Werkzeug Scrypt verification.
- Invalid password rejection.
- Successful upgrade to Django PBKDF2.
- Django verification after upgrade.
- Integer user ID preservation.
- Django and Werkzeug sample hash lengths within the 256-character field.

The actual live Supabase hash methods and live stored lengths were not inspected and remain unresolved.

### Settings audit

- Development settings use isolated SQLite.
- Test settings use isolated in-memory SQLite.
- Production settings require `DJANGO_SECRET_KEY` or `SECRET_KEY`, `DATABASE_URL`, and `DJANGO_ALLOWED_HOSTS`.
- Production settings reject missing configuration and SQLite URLs.
- Production URL parsing now supports PostgreSQL URL schemes and percent-decoded credentials.

### Legacy model audit

All existing legacy Django models use `managed = False` and explicit database table names. The audit found no generated migration for legacy table creation or alteration.

The live database types, defaults, indexes, constraints, sequences, RLS policies, and role privileges remain unverified.

### Existing plaintext credential issue

The audit confirmed that `app.py` signup and `init_db.py` initialization append plaintext passwords to `registered_users.md`. The file was not read or deleted.

This unsafe behavior must be removed before production replacement. It is outside daily progress implementation and remains pending approval for the security fix stage.

### Stage 0 test results

Commands after audit fixes:

```text
python manage.py check
python manage.py test tests.test_stage1 --settings=eloa.settings.test -v 2
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check --verbosity 2
```

Actual results:

- Django system check: passed.
- 13 Stage 1 audit tests: passed.
- Migration generation check: `No changes detected`.
- No production database connection or production SQL occurred.

### Stage 0 status

Stage 0 is complete. Stage 1 foundation issues found during the audit were fixed. Daily progress models, UI, analytics, deployment changes, and existing Flask behavior remain unchanged. Waiting for explicit approval before Stage 1 corrections or Stage 2 implementation.

## 19. Stage 1 Compatibility Continuation

Stage 1 continued only with Django foundation compatibility corrections. It did not implement daily progress tracking, analytics, UI changes, or deployment changes.

### Compatibility issue corrected

Django login/session handling may update `last_login` through Django's login signal. The legacy `user` table has no `last_login` column, so a model field for `last_login` would cause a database write to a nonexistent column.

The legacy user model now exposes an in-memory `last_login` property and overrides `save()` to ignore a save operation that contains only `last_login`. Password upgrades still use normal field saves and update only `password_hash`.

### Stage 1 verification

Added coverage for:

- Django `login()` creating a session.
- The legacy integer user ID being stored as the authentication session ID.
- `last_login` updates without writing a nonexistent legacy column.

The test suite now executes 14 isolated tests.

Executed commands:

```text
python manage.py test tests.test_stage1 --settings=eloa.settings.test -v 2
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check --verbosity 2
python manage.py check
```

Actual results:

- 14 tests passed.
- Django system check passed.
- Migration generation reported `No changes detected`.
- No legacy table migration was generated.
- No production database connection or SQL occurred.

### Stage 1 status

Stage 1 foundation and authentication compatibility are complete.

Remaining work must wait for explicit approval:

- Remove plaintext password logging from the Flask fallback in an approved security stage.
- Verify live Supabase schema facts from a read-only or disposable snapshot.
- Implement Stage 2 daily progress database architecture.

## 20. Stage 2 Daily Progress Architecture

Stage 2 added only the design and isolated migration foundation for `daily_goal_progress`. It did not implement daily-progress endpoints, UI, analytics, or target-edit behavior.

### New model

[tasks/models.py](/d:/Projects/To%20-do/tasks/models.py) now contains `DailyGoalProgress`, managed normally by Django.

Database fields:

- `id`: BigAutoField primary key
- `task_id`: foreign key to `task.id`
- `user_id`: foreign key to `user.id`
- `log_date`: date
- `actual_value`: Numeric(12,4)
- `target_value_snapshot`: Numeric(12,4)
- `unit_snapshot`: varchar(50)
- `completion_percentage`: Numeric(8,3)
- `notes`: text
- `created_at`: timezone-aware timestamp when supported by Django/PostgreSQL settings
- `updated_at`: timezone-aware timestamp

Database constraints:

- Unique constraint on `(task_id, log_date)`
- Nonnegative actual value check
- Positive target snapshot check
- Nonnegative completion percentage check
- Composite index on `(task_id, log_date)`
- Composite index on `(user_id, log_date)`

The migration also includes a migration-state representation of the unmanaged `Task` model with `managed=False`. Its SQL operation is a no-op.

### Migration safety

The generated migration is [tasks/migrations/0001_initial.py](/d:/Projects/To%20-do/tasks/migrations/0001_initial.py).

`sqlmigrate tasks 0001` showed:

- No SQL operation for `Task`
- `CREATE TABLE daily_goal_progress`
- Unique constraint
- Check constraints
- Indexes
- Foreign keys to `task.id` and `user.id`

The migration does not drop, alter, rename, truncate, or recreate legacy tables.

### Ownership limitation

The progress table has separate foreign keys for `task_id` and `user_id`. PostgreSQL cannot verify that every task belongs to the matching user from these separate foreign keys alone.

Stage 2 therefore documents application-level ownership enforcement as mandatory for later endpoints:

- Resolve the Task using the authenticated user.
- Set `user_id` from the authenticated user.
- Reject progress writes where task and user do not match.

A database composite key or trigger could enforce stronger consistency after live schema inspection, but that is not included in Stage 2.

### Snapshot behavior

Historical snapshots are independent of later task changes:

- `target_value_snapshot`
- `unit_snapshot`
- `completion_percentage`

Changing `Task.target_value` or `Task.unit` does not rewrite existing progress rows.

### Stage 2 tests

The isolated suite now contains 22 tests.

Coverage added for Stage 2:

- Creating a task does not create progress.
- One record per `(task_id, log_date)`.
- Explicit zero is valid.
- Negative actual values are rejected.
- Above-target actual values preserve percentages above 100%.
- Historical target snapshots remain unchanged after a task target edit.
- Migration state leaves Task unmanaged.
- Migration creates only the progress table.
- Migration contains the unique task/date constraint.
- Migration contains the user/date index.

Executed commands:

```text
python manage.py makemigrations tasks --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check --verbosity 2
python manage.py sqlmigrate tasks 0001 --settings=eloa.settings.test
python manage.py test tests.test_stage1 --settings=eloa.settings.test -v 1
python manage.py migrate tasks --settings=eloa.settings.test --plan
```

Actual result:

- 22 tests passed.
- Migration state reports `No changes detected`.
- Migration SQL creates only `daily_goal_progress`.
- SQLite isolated migration applied successfully in the test database.
- No PostgreSQL/Supabase connection occurred.

### Database implication

This stage has not been applied to production.

Before production migration, a disposable PostgreSQL/Supabase snapshot must verify:

- Legacy foreign-key definitions and sequences.
- Existing table and column types.
- Existing role privileges.
- RLS status and policy impact.
- PostgreSQL Numeric behavior for all migration fields.
- Whether the separate task/user ownership can be enforced by an additional database mechanism.

## 21. Stage 3 Daily Progress Backend

Stage 3 implements the backend only. It does not redesign UI, implement analytics, or modify the existing Flask checkbox behavior.

### Files created

- `tasks/forms.py`
- `tasks/services.py`
- `tasks/views.py`
- `tasks/urls.py`
- `tests/test_stage3.py`

### Files modified

- `eloa/urls.py`: added `/django/tasks/` routes.
- `MIGRATION_PLAN.md`: added Stage 3 status and test results.

### Endpoint behavior

The progress endpoints are:

- `POST/PUT /django/tasks/<task_id>/progress/`
- `GET /django/tasks/<task_id>/progress/history/?log_date=YYYY-MM-DD`
- `GET /django/tasks/<task_id>/progress/history/`

The save endpoint accepts JSON or form payloads.

Behavior:

- Requires Django authentication.
- Uses Django CSRF protection.
- Resolves tasks with both task ID and authenticated user ID.
- Rejects cross-user task access with HTTP 404.
- Rejects negative actual values.
- Rejects non-measurable tasks.
- Rejects missing or invalid units and targets.
- Updates only the selected task/date record.
- Uses `update_or_create` plus a database unique constraint.
- Preserves the original target/unit snapshot for an existing date.
- Computes completion percentage using Decimal arithmetic.
- Accepts explicit zero and percentages above 100.
- Allows task completion to be set explicitly through `mark_task_complete`.
- Does not mark task status complete automatically from partial progress.

When `mark_task_complete` is omitted, task status remains unchanged. When it is `true`, status becomes `completed`. When it is `false`, status becomes `pending`.

### Missing versus zero

A missing progress row returns `status: "not_logged"` for a requested date. An existing row with `actual_value="0.0000"` is a distinct logged-zero record.

### Historical snapshots

New entries copy the current task target and unit into target/unit snapshots. Editing an existing row retains its existing snapshots and recalculates percentage from the saved snapshot.

### Stage 3 tests

The Stage 3 suite covers:

- Task creation without progress.
- One record per task/date.
- Update of today's or a historical date.
- Explicit zero.
- Missing-date distinction.
- Above-target percentages.
- Negative rejection.
- Historical target snapshot preservation.
- Separate explicit task completion.
- Cross-user save rejection.
- Cross-user history rejection.

Combined Stage 1 and Stage 3 test run:

```text
python manage.py test tests.test_stage1 tests.test_stage3 --settings=eloa.settings.test -v 1
```

Actual result:

- 32 tests passed.
- 0 failures.

Additional checks:

```text
python manage.py check --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check
```

Actual results:

- Django system check passed.
- No migration changes detected.

### Stage 3 database implications

No migration was added in Stage 3.

No production database connection or SQL occurred.

The endpoints use the isolated migration model and do not modify legacy task columns during progress writes.

The implementation still relies on application-level consistency between `task.user_id` and `progress.user_id`. No database trigger or composite key was added.

### Stage 3 status

Stage 3 is complete. Existing Flask task/checkbox behavior remains unchanged. No UI, analytics, redesign, or deployment work was implemented.

Waiting for explicit approval before Stage 4.

## 22. Stage 4 Daily Quantity-Entry UI

Stage 4 added a Django task board and quantity-entry interaction. It did not redesign the whole application, modify existing Flask templates, or change existing Flask checkbox behavior.

### Files created

- `django_templates/base.html`
- `django_templates/tasks/board.html`
- `static/django/css/base.css`
- `static/django/css/tasks.css`
- `static/django/js/progress.js`
- `tests/test_stage4.py`

### Files modified

- `tasks/urls.py`: added Django task board and regular-task toggle routes.
- `tasks/views.py`: added task-board rendering and regular-task toggle behavior.
- `eloa/urls.py`: already includes `/django/tasks/`.
- `MIGRATION_PLAN.md`: documents Stage 4 status.

The existing Flask files [templates/base.html](/d:/Projects/To%20-do/templates/base.html), [static/js/tasks.js](/d:/Projects/To%20-do/static/js/tasks.js), [app.py](/d:/Projects/To%20-do/app.py), and its templates remain unchanged.

### Django UI behavior

The Django task board:

- Lists measurable and regular tasks for the authenticated user.
- Shows the configured daily target and unit.
- Opens a quantity-entry dialog for measurable tasks.
- Defaults to today's date.
- Loads an existing date record for editing.
- Distinguishes not logged from a loaded zero record.
- Requires an actual quantity.
- Allows an optional note.
- Allows an explicit choice to mark or leave the task complete.
- Uses CSRF on progress and regular-task saves.

Creation-time `task.actual_value` is not exposed in the Django task board or used to prefill progress.

### Measurable checkbox behavior

Measurable checkboxes do not call the old Flask toggle endpoint.

In the Django interface:

- Clicking or changing a measurable checkbox opens the quantity dialog.
- The checkbox is immediately restored to an uncommitted visual state.
- Numerical progress and task status remain separate.
- The dialog sends `mark_task_complete` explicitly.

Regular task checkboxes use a Django endpoint that toggles only normal task status.

### Existing Flask bug

The existing Flask implementation remains unchanged during Stage 4. It still contains the previously identified bug:

- The Flask modal exposes creation-time `actual_value`.
- The Flask checkbox route can reuse `task.actual_value`.
- The Django quantity UI does not route to or alter that behavior.

Correcting the existing Flask fallback checkbox requires a later implementation stage and must preserve it until Django replacement is tested.

### Stage 4 tests

```text
python manage.py test tests.test_stage4 --settings=eloa.settings.test -v 2
python manage.py test tests.test_stage1 tests.test_stage3 tests.test_stage4 --settings=eloa.settings.test -v 1
python manage.py check --settings=eloa.settings.test
```

Actual results:

- Stage 4 suite: 4 tests passed.
- Combined Stage 1/3/4 suite: 36 tests passed.
- Django system check passed.

The combined suite also verified that measurable tasks do not expose creation-time actual value in the Django board and that regular tasks retain normal toggle behavior.

### Stage 4 database and deployment effects

- No migration was added.
- No Supabase or production database operation occurred.
- No deployment configuration changed.
- Existing Flask files and Vercel configuration remain unchanged.
- No analytics, Chart.js, or redesign of authentication/pages was implemented.

Waiting for explicit approval before Stage 5.

## 23. Stage 5 Goal-Wise Analytics

Stage 5 adds owner-filtered goal analytics and charts. It does not redesign the complete application or modify deployment assets.

### Files created

- `analytics/services.py`
- `analytics/urls.py`
- `analytics/views.py`
- `django_templates/analytics/goals.html`
- `static/django/css/analytics.css`
- `static/django/js/analytics.js`
- `tests/test_stage5.py`

### Files modified

- `eloa/urls.py`: added `/django/analytics/`.
- `MIGRATION_PLAN.md`: documents Stage 5 implementation and test results.

### Analytics rules

All goal analytics:

- Start from progress rows filtered by authenticated user and task.
- Exclude legacy `Task.actual_value`.
- Support 7, 30, 90, and all-time periods.
- Use inclusive calendar dates.
- Treat missing rows as `not_logged`.
- Treat explicit zero rows as logged zero.
- Use each row's target snapshot.
- Use Decimal arithmetic for totals, averages, and consistency.
- Preserve achievement percentages above 100.
- Cap chart visual progress through chart presentation only.

Calculated metrics:

- Daily target
- Today's actual
- Today's achievement percentage
- Period total
- Average per logged day
- Logged-day count
- Target-achieved count
- Consistency: logged days divided by elapsed calendar days
- Best-performing day
- Ordered date trend

Target-achieved counting uses stored completion percentage greater than or equal to 100. Missing dates are never counted.

### Chart behavior

Chart.js is loaded only in the goal analytics template. It is not loaded by task, authentication, or base-only Django routes.

The page creates:

- Actual versus target line chart
- Achievement percentage chart
- A status-labelled historical table

### Stage 5 tests

Executed:

```text
python manage.py test tests.test_stage5 --settings=eloa.settings.test -v 1
python manage.py test tests.test_stage1 tests.test_stage3 tests.test_stage4 tests.test_stage5 --settings=eloa.settings.test -v 1
python manage.py check --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check
```

Actual results:

- Stage 5 suite: 7 tests passed.
- Combined suite: 43 tests passed.
- Django system check passed.
- Migration check: `No changes detected`.

The Stage 5 suite verifies:

- 7-day totals and averages.
- Missing days are not zero or achieved.
- Explicit zero remains logged.
- Historical snapshots appear in trends.
- Best-performing day selection.
- Cross-user data rejection.
- Goal page owner filtering.

### Database and deployment effects

- No new migration was generated.
- No Supabase or production database operation occurred.
- Chart.js is external and loads only on the analytics page.
- No production deployment or Vercel configuration changed.
- Existing Flask analytics remains unchanged.

Waiting for explicit approval before Stage 6.

## 24. Stage 6 UI Redesign and Theme

Stage 6 redesigns only the Django-facing shell, auth screen, task board, and analytics page. Existing Flask templates and CSS remain fallback surfaces and are unchanged.

### Files created

- `accounts/forms.py`
- `accounts/views.py`
- `accounts/urls.py`
- `django_templates/accounts/login.html`
- `static/django/css/auth.css`
- `static/django/js/theme.js`

### Files modified

- `django_templates/base.html`
- `static/django/css/base.css`
- `static/django/css/tasks.css`
- `static/django/css/analytics.css`
- `eloa/urls.py`
- `tests/test_stage6.py`
- `MIGRATION_PLAN.md`

### Theme implementation

The Django shell applies:

- Light forest/cream palette.
- Dark dusty-purple/charcoal palette.
- Persistent `localStorage` theme preference.
- System preference fallback on first visit.
- Shared header, typography, spacing, form, button, and surface tokens.

The dark palette uses the specified core colors:

- `#24212A`
- `#34303B`
- `#81708F`
- `#B9A9C8`

The light palette uses:

- `#F5F1E7`
- `#E8E2D4`
- `#345B46`
- `#78917B`

### Authentication UI

The Django login page uses the existing custom backend and legacy integer user model.

It:

- Verifies legacy Werkzeug hashes.
- Upgrades successful Werkzeug hashes.
- Rejects invalid credentials without hash changes.
- Allows logout through a POST route.
- Uses CSRF protection.
- Does not create or require an `AbstractUser` replacement table.

### Responsive layout

The task and analytics layouts adapt to mobile widths:

- Task rows collapse actions beneath details.
- Analytics selectors and metrics become single-column layouts.
- Dialog and auth surfaces remain contained on narrow screens.
- Chart containers remain responsive.

### Asset isolation

- Shared Django CSS is in `static/django/css/base.css`.
- Task CSS loads only on the task page.
- Analytics CSS loads only on analytics pages.
- Auth CSS loads only on login.
- Chart.js loads only on analytics pages with measurable goals.
- No external font dependency is introduced.

### Stage 6 tests

Executed:

```text
python manage.py test tests.test_stage6 --settings=eloa.settings.test -v 1
python manage.py test tests.test_stage1 tests.test_stage3 tests.test_stage4 tests.test_stage5 tests.test_stage6 --settings=eloa.settings.test -v 1
python manage.py check --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check
```

Actual results:

- Stage 6 suite: 5 tests passed.
- Combined Stage 1/3/4/5/6 suite: 48 tests passed.
- Django system check passed.
- No migration changes detected.

### Stage 6 boundaries

- Existing Flask UI and checkbox behavior remain unchanged.
- Plaintext password logging remains in the Flask fallback until an approved security stage.
- No production database operation or deployment occurred.
- The redesign is Django-only and can remain inactive from Flask fallback routing.

Waiting for explicit approval before Stage 7.

## 25. Stage 7 Security and Performance

Stage 7 fixes credential logging and strengthens the Django performance/security boundary.

### Files created

- `tests/test_stage7.py`

### Files modified

- `app.py`: removed plaintext password-file logging and raw task/health exception details.
- `init_db.py`: removed plaintext password-file logging.
- `tasks/views.py`: added bounded progress-history pagination.
- `eloa/settings/base.py`: added clickjacking frame denial.
- `MIGRATION_PLAN.md`: documents Stage 7.

### Credential security

The Flask signup and CLI initialization paths no longer append passwords or usernames/password pairs to `registered_users.md`.

The existing historical `registered_users.md` file was not deleted or rewritten.

The Django backend continues to avoid plaintext password logging and only updates a legacy password field after successful verification.

### Error security

Flask task-save and health responses no longer return raw exception text.

Database health now reports availability as a boolean rather than exposing `db_error`.

The Django progress API uses generic validation and service errors rather than raw database exception details.

### Ownership

Progress save/detail endpoints filter both task ID and `request.user.pk`.

Analytics querysets filter user and task.

The task board filters tasks by current user.

Cross-user task and progress access remains rejected.

### Pagination and assets

Progress history supports:

- `page`
- `page_size`
- Maximum page size 365
- Page count and total metadata

Page-specific Django CSS remains separate. Chart.js remains analytics-only.

Analytics uses database aggregation for totals and counts, while generating the bounded date trend in Python.

### Stage 7 tests

Commands:

```text
python manage.py test tests.test_stage7 --settings=eloa.settings.test -v 2
python manage.py test tests.test_stage1 tests.test_stage3 tests.test_stage4 tests.test_stage5 tests.test_stage6 tests.test_stage7 --settings=eloa.settings.test -v 1
python manage.py check --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check
```

Actual results:

- Stage 7 suite: 5 tests passed.
- Combined suite: 53 tests passed.
- Django system check passed.
- No migration changes detected.

### Production boundaries

No Supabase operation occurred.

No production environment variable or deployment change occurred.

No migration was applied.

Existing Flask remains operational after the credential-log removal.

Waiting for explicit approval before Stage 8.

## 26. Stage 8 Full Regression and Migration Verification

Stage 8 is the complete isolated verification and migration-safety stage. It does not deploy or connect to Supabase.

### Commands executed

```text
python manage.py test tests --settings=eloa.settings.test -v 1
python manage.py check --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check --verbosity 2
python manage.py sqlmigrate tasks 0001 --settings=eloa.settings.test
git --no-pager diff --check
git --no-pager status --porcelain=v2 --branch
```

### Results

- Full Django test suite: 53 tests passed.
- Django system check: passed.
- Migration check: `No changes detected`.
- Migration SQL: only creates `daily_goal_progress`; legacy Task SQL is a no-op.
- Source scans found no destructive migration patterns in Django foundation/code.
- Legacy models remain `managed=False`.
- Git whitespace check passed.

### Migration safety

The migration SQL contains:

- One `CREATE TABLE daily_goal_progress`
- One unique task/date constraint
- Three database check constraints
- Task/user foreign keys
- Task-date and user-date indexes
- No legacy table drop, create, alter, rename, truncate, or reset operation

The migration remains unexecuted against production.

### Security verification

Source scans verified:

- No Django password or password-hash logging.
- No plaintext password-file write remains in `app.py` or `init_db.py`.
- No raw `str(e)` exposure remains in reviewed Django endpoints.
- Cross-user task/progress endpoints remain owner-filtered.
- Progress endpoints use CSRF decorators.

The historical credential file was not deleted or sanitized.

### Performance verification

The isolated suite confirms:

- Page-specific Django CSS/JS boundaries.
- Chart.js is analytics-only.
- Progress history is paginated.
- Analytics uses Django aggregation and ordered daily records.
- No Redis or external cache infrastructure was introduced.

### Remaining live verification gates

Before any production migration or Django replacement:

1. Read-only live Supabase schema snapshot.
2. Verify exact live types, nullability, defaults, sequences, indexes, constraints and foreign-key actions.
3. Verify live password hashes and 256-character column behavior.
4. Verify RLS and database role privileges.
5. Test the additive migration on a disposable PostgreSQL database or snapshot.
6. Verify Vercel Django runtime, WSGI/static asset and environment behavior.
7. Back up Supabase and prepare additive rollback.
8. Obtain explicit approval before migration or deployment.

### Stage 8 status

Stage 8 is complete.

No production database operation occurred.

No deployment configuration or environment variable change occurred.

The existing Flask application remains available.

Waiting for explicit approval before Stage 9.

## 27. Stage 9 Deployment Preparation

Stage 9 prepared deployment and rollback documentation without activation.

### Files created

- `api/django_index.py`
- `vercel.django.json`
- `.python-version`
- `DEPLOYMENT_PLAN.md`
- `tests/test_stage9.py`

### Files modified

- `.gitignore`: ignores `django_staticfiles/`
- `MIGRATION_PLAN.md`: records Stage 9

No existing `vercel.json` or `api/index.py` content was replaced in Stage 9.

### Django Vercel preparation

The prepared inactive handler imports `eloa.settings.production` and exports a WSGI `app`.

Vercel Django support was verified against current official documentation:

- Vercel detects Django from `manage.py`.
- `WSGI_APPLICATION` resolves the WSGI entrypoint.
- Static assets collect automatically with `STATIC_ROOT`.
- A 60-second function duration can be configured.
- Python 3.12 is available and pinned.

The active deployment remains the Flask handler.

### Backup and rollback

Deployment planning requires:

- A Supabase backup or point-in-time snapshot.
- Read-only live schema verification.
- A disposable PostgreSQL migration test.
- PostgreSQL SQL review.
- A Flask fallback deployment.
- Reversal only of the additive progress migration if needed.
- No rollback of legacy users, tasks or analytics records.

### Stage 9 tests

```text
python manage.py test tests.test_stage9 --settings=eloa.settings.test -v 1
python manage.py test tests --settings=eloa.settings.test -v 1
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check
python manage.py check --settings=eloa.settings.test
```

Actual results:

- Stage 9 suite: 4 tests passed.
- Complete suite: 57 tests passed.
- Migration check: `No changes detected`.
- Django system check passed.
- Production-style startup check passed with explicit placeholder environment values.

### Stage 9 stop

No deployment command was executed.

No production environment variable was changed.

No Supabase SQL or migration was executed.

No active Vercel configuration was replaced.

The Django handler and `vercel.django.json` remain inactive.

Waiting for explicit approval before any live backup, snapshot, migration, preview deployment or production activation.

## 28. Final Implementation Handoff

The migration work is complete through Stage 9 on branch `django-migration`.

### Completed areas

- Stage 0: Stage 1 audit
- Stage 1: Django foundation and legacy compatibility
- Stage 2: Additive daily progress database architecture
- Stage 3: Daily progress backend and ownership endpoints
- Stage 4: Daily quantity-entry UI and checkbox separation
- Stage 5: Goal-wise analytics and Chart.js integration
- Stage 6: Django theme, auth, task and analytics redesign
- Stage 7: Credential cleanup and performance/security improvements
- Stage 8: Full isolated regression and migration verification
- Stage 9: Vercel deployment and rollback preparation

### Final verification

The complete isolated test suite passed 57 tests.

Verified commands included:

```text
python manage.py test tests --settings=eloa.settings.test -v 1
python manage.py check --settings=eloa.settings.test
python manage.py makemigrations --settings=eloa.settings.test --dry-run --check
python manage.py sqlmigrate tasks 0001 --settings=eloa.settings.test
git --no-pager diff --check
```

Migration SQL creates only `daily_goal_progress`. It emits no SQL for the unmanaged legacy `Task` model.

### Final production restrictions

Not performed:

- Supabase connection or live schema inspection
- Supabase migration
- Supabase data modification
- Production environment changes
- Vercel deployment
- Active handler replacement
- Active database configuration
- Historical credential-file deletion

### Required approval before production

Explicit approval is required for:

- A verified Supabase backup or snapshot
- Read-only live schema verification
- Additive PostgreSQL migration testing
- Production environment variable configuration
- Django preview deployment
- Django migration execution
- Production route/handler activation
- Removal of Flask fallback

The Flask application remains available until Django passes live verification and replacement is explicitly approved.
