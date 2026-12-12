from datetime import timedelta
from decimal import Decimal

from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import Coalesce

from tasks.models import DailyGoalProgress


ZERO = Decimal("0")


def calculate_goal_analytics(*, user, task, period="7", today=None):
    if not task.is_measurable:
        return None

    from datetime import date

    today = today or date.today()

    owner_rows = DailyGoalProgress.objects.filter(
        user_id=user.pk,
        task_id=task.pk,
        task__user_id=user.pk,
    )

    period = str(period)
    if period == "7":
        start_date = today - timedelta(days=6)
    elif period == "30":
        start_date = today - timedelta(days=29)
    elif period == "90":
        start_date = today - timedelta(days=89)
    else:
        earliest = owner_rows.order_by("log_date").values_list(
            "log_date",
            flat=True,
        ).first()
        start_date = earliest or today

    period_rows = owner_rows.filter(
        log_date__gte=start_date,
        log_date__lte=today,
    )

    aggregate = period_rows.aggregate(
        total_actual=Coalesce(Sum("actual_value"), ZERO),
        average_actual=Coalesce(
            Avg("actual_value"),
            ZERO,
        ),
        logged_days=Count("id"),
        achieved_days=Count(
            "id",
            filter=Q(completion_percentage__gte=Decimal("100")),
        ),
    )

    logged_rows = period_rows.order_by("log_date")
    by_date = {
        row.log_date: row
        for row in logged_rows
    }

    trend = []
    best_row = None
    cursor = start_date
    while cursor <= today:
        row = by_date.get(cursor)
        if row:
            actual = row.actual_value
            target = row.target_value_snapshot
            percentage = row.completion_percentage
            status = "achieved" if percentage >= Decimal("100") else (
                "partial" if actual > ZERO else "zero"
            )
            if best_row is None or row.completion_percentage > best_row.completion_percentage:
                best_row = row
        else:
            actual = None
            target = None
            percentage = None
            status = "not_logged"

        trend.append({
            "date": cursor.isoformat(),
            "actual": str(actual) if actual is not None else None,
            "target": str(target) if target is not None else None,
            "percentage": str(percentage) if percentage is not None else None,
            "status": status,
        })
        cursor += timedelta(days=1)

    elapsed_days = (today - start_date).days + 1
    logged_days = aggregate["logged_days"]
    consistency = (
        Decimal(logged_days) * Decimal("100") / Decimal(elapsed_days)
    ).quantize(Decimal("0.001"))

    total_actual = aggregate["total_actual"].quantize(Decimal("0.0001"))
    average_actual = aggregate["average_actual"].quantize(Decimal("0.0001"))

    today_row = by_date.get(today)
    today_actual = today_row.actual_value if today_row else None
    today_target = today_row.target_value_snapshot if today_row else (
        Decimal(str(task.target_value)).quantize(Decimal("0.0001"))
        if task.target_value is not None
        else None
    )
    today_percentage = (
        today_row.completion_percentage
        if today_row
        else None
    )

    return {
        "period": period,
        "start_date": start_date.isoformat(),
        "end_date": today.isoformat(),
        "daily_target": str(today_target) if today_target is not None else None,
        "unit": (
            today_row.unit_snapshot
            if today_row
            else (task.unit or "")
        ),
        "today_actual": str(today_actual) if today_actual is not None else None,
        "today_percentage": (
            str(today_percentage)
            if today_percentage is not None
            else None
        ),
        "today_status": (
            "not_logged"
            if today_row is None
            else (
                "achieved"
                if today_row.completion_percentage >= Decimal("100")
                else "partial"
                if today_row.actual_value > ZERO
                else "zero"
            )
        ),
        "total_actual": str(total_actual),
        "average_actual": str(average_actual),
        "logged_days": logged_days,
        "achieved_days": aggregate["achieved_days"],
        "consistency": str(consistency),
        "elapsed_days": elapsed_days,
        "best_day": (
            {
                "date": best_row.log_date.isoformat(),
                "actual": str(best_row.actual_value),
                "percentage": str(best_row.completion_percentage),
            }
            if best_row
            else None
        ),
        "trend": trend,
    }
