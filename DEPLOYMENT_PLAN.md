# Eloa Django Deployment and Rollback Plan

## Status

This is an unactivated preparation plan.

It does not:

- Deploy Django
- Replace the Flask Vercel handler
- Add or modify production environment variables
- Run a Supabase migration
- Change the existing `vercel.json`
- Change production database data

The existing Flask handler remains the active Vercel entry.

## Current Flask Deployment

The active files are:

- `vercel.json`
- `api/index.py`
- `app.py`

They remain available as the production fallback.

## Prepared Django Entrypoint

The inactive Django handler is:

- `api/django_index.py`

It exports `app` using `django.core.wsgi.get_wsgi_application()` and defaults to production settings.

The prepared inactive configuration is:

- `vercel.django.json`

It routes all paths to `/api/django_index` and configures a 60-second function duration.

These files must not replace active Flask configuration until explicit approval.

## Vercel Runtime Notes

Current Vercel documentation states:

- Django projects are detected from `manage.py`.
- Vercel discovers `WSGI_APPLICATION` or `ASGI_APPLICATION`.
- Django static assets are collected automatically when `STATIC_ROOT` is configured.
- Static files are served through the Vercel CDN.
- WSGI and ASGI applications are supported.
- Python versions 3.12, 3.13, and 3.14 are available.

This project:

- Uses WSGI.
- Defines `WSGI_APPLICATION`.
- Defines `STATIC_ROOT`.
- Uses isolated development/test database settings.
- Uses production PostgreSQL-only settings.

The Python version is pinned to 3.12 through `.python-version`.

## Required Environment Variables for Django

Before any approved Django deployment, the Vercel environment must contain:

- `DJANGO_SETTINGS_MODULE=eloa.settings.production`
- `DJANGO_SECRET_KEY`
- `DATABASE_URL`
- `DJANGO_ALLOWED_HOSTS`
- Optional `DJANGO_CONN_MAX_AGE`

Do not copy credentials into source control or this repository.

Current production must not be updated during preparation.

## Static Assets

Vercel will collect assets through Django's configured `STATIC_ROOT`.

Template static paths use `/django-static/...`.

Chart.js is intentionally loaded only from the Django analytics template.

No WhiteNoise dependency is required unless local or preview behavior proves it necessary.

## Pre-Deployment Supabase Gate

Before applying an additive migration:

1. Create a verified backup or point-in-time recovery snapshot.
2. Export read-only schema inventory:
   - tables
   - columns
   - defaults
   - nullability
   - constraints
   - indexes
   - sequences
   - foreign keys
   - RLS status
   - role privileges
3. Verify live `password_hash` column length and existing hash prefixes.
4. Test `tasks.0001_initial` against a disposable PostgreSQL database or Supabase snapshot.
5. Inspect generated PostgreSQL SQL, not only SQLite SQL.
6. Apply migration only after explicit approval.

The migration must create only `daily_goal_progress`.

It must not:

- Drop legacy tables
- Recreate legacy tables
- Alter legacy columns
- Truncate legacy records
- Reset sequences
- Change primary keys
- Replace the legacy user table

## Deployment Validation Gate

Before activation:

1. Build a Django preview deployment.
2. Verify `/django/health/` starts successfully.
3. Verify static assets load through the CDN.
4. Verify login against existing users.
5. Verify Werkzeug hash verification and one-time hash upgrade.
6. Verify existing tasks are readable.
7. Verify existing analytics remain readable.
8. Verify progress create/update/delete/owner behavior.
9. Verify analytics calculations and chart asset loading.
10. Verify mobile and desktop layouts.
11. Verify no credentials appear in responses or logs.
12. Verify database connection pooling and cold starts.

No migration or production replacement occurs until all gates pass.

## Rollback Plan

### Before Django activation

- Keep the existing Flask `vercel.json` and `api/index.py` unchanged.
- Keep Django handler inactive.
- Rollback is to continue using Flask; no database rollback is needed.

### After Django migration but before full approval

1. Restore Django routes to an inactive state.
2. Restore active `vercel.json` to the Flask configuration.
3. Redeploy the Flask fallback.
4. Reverse only `tasks.0001_initial` if the progress table must be removed.

Rollback must not delete legacy users, tasks or analytics logs.

### After active Django deployment

- Preserve the Supabase point-in-time backup until sign-off.
- Retain the Flask commit/configuration in Git.
- If an application-only issue occurs, route traffic back to Flask.
- If a schema issue occurs, reverse only the additive progress migration after database verification.

## Approval Required

The following actions remain prohibited until the user explicitly approves:

- Replacing `vercel.json`
- Replacing `api/index.py`
- Setting production environment variables
- Running Django migrations on Supabase
- Deploying Django to Vercel
- Removing Flask fallback
- Activating the Django handler
