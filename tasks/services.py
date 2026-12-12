from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db import IntegrityError, transaction

from .models import DailyGoalProgress


FOUR_PLACES = Decimal("0.0001")
THREE_PLACES = Decimal("0.001")


def decimal_from_legacy_float(value):
    if value is None:
        raise ValueError("The goal target is not configured.")
    try:
        return Decimal(str(value)).quantize(FOUR_PLACES)
    except (InvalidOperation, ValueError):
        raise ValueError("The goal target is invalid.")


def calculate_completion_percentage(actual_value, target_value):
    if target_value <= 0:
        raise ValueError("The goal target must be positive.")
    percentage = actual_value * Decimal("100") / target_value
    return percentage.quantize(THREE_PLACES, rounding=ROUND_HALF_UP)


@transaction.atomic
def save_daily_progress(
    *,
    task,
    user,
    log_date,
    actual_value,
    notes="",
    mark_task_complete=None,
):
    if not task.is_measurable:
        raise ValueError("This task is not configured as a measurable goal.")

    unit = (task.unit or "").strip()
    if not unit:
        raise ValueError("The goal unit is not configured.")

    target = decimal_from_legacy_float(task.target_value)
    if target <= 0:
        raise ValueError("The goal target must be positive.")

    actual = Decimal(actual_value).quantize(
        FOUR_PLACES,
        rounding=ROUND_HALF_UP,
    )
    if actual < 0:
        raise ValueError("Progress cannot be negative.")

    existing = (
        DailyGoalProgress.objects.select_for_update()
        .filter(task=task, log_date=log_date)
        .first()
    )

    if existing:
        target_snapshot = existing.target_value_snapshot
        unit_snapshot = existing.unit_snapshot
    else:
        target_snapshot = target
        unit_snapshot = unit

    if target_snapshot <= 0:
        raise ValueError("The saved target snapshot is invalid.")

    percentage = calculate_completion_percentage(actual, target_snapshot)

    try:
        progress, created = DailyGoalProgress.objects.update_or_create(
            task=task,
            log_date=log_date,
            defaults={
                "user": user,
                "actual_value": actual,
                "target_value_snapshot": target_snapshot,
                "unit_snapshot": unit_snapshot,
                "completion_percentage": percentage,
                "notes": notes,
            },
        )
    except IntegrityError:
        progress = (
            DailyGoalProgress.objects.select_for_update()
            .get(task=task, log_date=log_date)
        )
        progress.user = user
        progress.actual_value = actual
        progress.completion_percentage = percentage
        progress.notes = notes
        progress.save(
            update_fields=[
                "user",
                "actual_value",
                "completion_percentage",
                "notes",
                "updated_at",
            ]
        )
        created = False

    if mark_task_complete is True:
        task.status = "completed"
        task.save(update_fields=["status"])
    elif mark_task_complete is False:
        task.status = "pending"
        task.save(update_fields=["status"])

    return progress, created
