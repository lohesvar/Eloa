# Stage 1 Database Compatibility Report

## Scope

This report documents source-code observations and isolated test results for Stage 1 only.

No live Supabase SQL was executed. No production schema or data was inspected or changed.

## Source-Code-Observed Legacy Schema

### `user`

| Column | Source type | Source nullability/default observation |
|---|---|---|
| `id` | Integer | Primary key |
| `username` | `varchar(80)` | Required; unique; indexed in SQLAlchemy |
| `password_hash` | `varchar(256)` | Required |
| `created_at` | SQLAlchemy `DateTime` | Optional in model declaration; application default uses timezone-aware UTC |

Observed SQLAlchemy relationships:

- One user has many tasks.
- One user has many analytics logs.

The live PostgreSQL constraints, indexes, sequence behavior, defaults, and actual foreign-key cascade actions remain unverified.

### `task`

| Column | Source type | Source nullability/default observation |
|---|---|---|
| `id` | Integer | Primary key |
| `user_id` | Integer | Required; foreign key to `user.id`; indexed in SQLAlchemy |
| `title` | `varchar(250)` | Required |
| `description` | Text | Optional |
| `category` | `varchar(20)` | Required; application default `daily` |
| `priority` | `varchar(10)` | Required; application default `medium` |
| `status` | `varchar(20)` | Required; application default `pending` |
| `due_date` | Date | Optional |
| `created_at` | SQLAlchemy `DateTime` | Optional in model declaration; application default uses timezone-aware UTC |
| `completed_at` | SQLAlchemy `DateTime` | Optional |
| `is_measurable` | Boolean | Optional in model declaration; application default `False` |
| `target_value` | Double precision/SQLAlchemy Float | Optional |
| `actual_value` | Double precision/SQLAlchemy Float | Optional |
| `unit` | `varchar(50)` | Optional |
| `progress_assessment` | `varchar(30)` | Optional |
| `notes` | Text | Optional |

Observed relationship:

- Many tasks belong to one user through `task.user_id`.

The live database foreign-key behavior, indexes, defaults, and constraints remain unverified.

### `analytics_log`

| Column | Source type | Source nullability/default observation |
|---|---|---|
| `id` | Integer | Primary key |
| `user_id` | Integer | Required; foreign key to `user.id`; indexed in SQLAlchemy |
| `task_id` | Integer | Optional; foreign key to `task.id`; source requests `ON DELETE SET NULL` |
| `log_date` | Date | Required |
| `category` | `varchar(20)` | Required |
| `performance_percentage` | Double precision/SQLAlchemy Float | Required |
| `status` | `varchar(20)` | Required |
| `created_at` | SQLAlchemy `DateTime` | Optional in model declaration; application default uses timezone-aware UTC |

The live database foreign-key action for `task_id`, sequence values, defaults, constraints, and RLS state remain unverified.

## Existing Password Hash Format

The Flask model creates and verifies password hashes with Werkzeug:

- `generate_password_hash(password)`
- `check_password_hash(password_hash, password)`

Source-code observation does not identify the exact existing hash method or iteration count. Werkzeug formats are encoded strings, commonly beginning with prefixes such as:

- `pbkdf2:sha256:...`
- `scrypt:...`
- Possibly another Werkzeug-supported method

The Stage 1 backend verifies both Werkzeug and Django formats and does not assume a particular prefix.

## Password Hash Length Compatibility

The source column is `varchar(256)`.

Isolated generated sample lengths:

- Django `PBKDF2PasswordHasher`: 89 characters
- Werkzeug `pbkdf2:sha256:600000`: 102 characters
- Werkzeug `scrypt`: 162 characters

The selected Django PBKDF2 upgrade hash fits comfortably in the existing 256-character column.

No live row values were inspected. A live read-only maximum-length and prefix query would be required only after approved implementation phases. No column modification is planned by Stage 1.

## Django Legacy Mapping

Django maps the legacy tables as follows:

- `accounts.LegacyUser`
- `tasks.Task`
- `analytics.AnalyticsLog`

All three models set `managed = False` and use explicit `db_table` values:

- `user`
- `task`
- `analytics_log`

Legacy integer primary keys are preserved.

The Django password field is named `password` but is mapped to the database column `password_hash` using `db_column="password_hash"`.

The Django application does not include migrations for these three apps. `MIGRATION_MODULES` disables migration generation for `accounts`, `tasks`, and `analytics`.

An isolated `makemigrations --dry-run --check` produced:

```text
No changes detected
```

This verified no legacy table migration operations were proposed in the isolated foundation.

## Authentication Compatibility

The `LegacyUserBackend`:

1. Finds a legacy user by username.
2. Checks an upgraded Django PBKDF2 hash using Django's password verifier.
3. Falls back to Werkzeug `check_password_hash` for legacy encoded hashes.
4. Calls `set_password()` only after a successful Werkzeug verification.
5. Saves only the password field, preserving the existing integer user ID.
6. Rejects invalid passwords without modifying the hash.

The backend never logs passwords or password hashes.

## Live Database Facts Requiring Verification

The following facts are currently unresolved and must be verified using a read-only isolated Supabase snapshot or equivalent approved database copy:

- Exact live PostgreSQL column types
- Exact nullability and defaults
- User and task primary-key sequences
- Live foreign-key constraints
- `analytics_log.task_id` delete behavior
- Existing indexes
- Existing check constraints
- Existing unique constraints
- RLS policies
- RLS enabled status
- Database role privileges
- Password hash prefixes and maximum stored length
- Whether live `task.actual_value` and `target_value` are truly float8/double precision

These items are assumptions or source-code observations, not live-database confirmations.

## Stage 2 Additive Table Findings

The isolated additive migration creates one managed table:

- `daily_goal_progress`

The migration:

- Does not emit SQL to create or alter `task`.
- Leaves `Task` in migration state with `managed=False`.
- Adds decimal numerical fields.
- Adds a task/date unique constraint.
- Adds user/date and task/date indexes.
- Adds zero/nonnegative/positive database checks.
- Adds foreign keys to the existing `task.id` and `user.id` models.

Database-side enforcement cannot prove the progress `user_id` matches the task owner. Application-level verification is required until a composite database constraint or trigger is separately designed and approved.

## Stage 0 Audit Status

The Stage 1 files were audited directly on the `django-migration` branch.

### Verified findings

- `tests/__init__.py` exists and test discovery is working.
- The test suite uses isolated in-memory SQLite.
- Development settings use isolated SQLite.
- Test settings use isolated in-memory SQLite.
- Production settings reject missing required environment variables.
- Production settings reject SQLite database URLs.
- Legacy models use `managed = False`.
- Legacy table names are explicit.
- Legacy integer primary keys are preserved.
- The password field maps to `password_hash`.
- Both Werkzeug and Django password verification paths are implemented.
- Django login preserves legacy integer IDs and does not persist a nonexistent `last_login` column.
- `makemigrations --dry-run --check` reports no changes.

### Password compatibility

The Django upgrade hash is PBKDF2 and fits within `varchar(256)` in isolated tests.

The audit expanded coverage to verify:

- Werkzeug PBKDF2 hash verification.
- Werkzeug Scrypt hash verification.
- Successful upgrade to a Django PBKDF2 hash.
- Django verification after upgrade.
- Password-hash length against 256 characters.

The actual live Supabase password prefixes and live maximum stored length remain unverified because no production database inspection was performed.

### Git staging state

The audit distinguished staged and unstaged changes using `git status --porcelain=v2`:

- `api/index.py` and `vercel.json` were already staged before Stage 1 foundation work.
- `.env.example`, `package-lock.json`, `package.json`, and `requirements.txt` had unstaged working-tree changes.
- Stage 1 Django foundation files and report files are untracked.

No existing staged or unstaged files were reset, stashed, cleaned, or overwritten. Stage 0 made no attempt to normalize or stage these pre-existing changes.

### Production URL handling

The audit added support for:

- `postgres://`
- `postgresql://`
- `postgresql+psycopg2://`

URL usernames and passwords are percent-decoded before passing credentials to Django.

### Existing credential logging

Source inspection confirms that `app.py` and `init_db.py` append plaintext passwords to `registered_users.md`. The historical file was not opened or deleted, and no plaintext credential values were added to the audit report.

Removing this unsafe logging remains a required security fix, but is outside the Stage 0 no-modification boundary and will require implementation in an approved security stage.
