from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_http_methods

from tasks.models import Task

from .services import calculate_goal_analytics


@login_required
@require_http_methods(["GET"])
def goal_analytics(request):
    tasks = (
        Task.objects.filter(
            user_id=request.user.pk,
            is_measurable=True,
        )
        .order_by("title", "id")
    )
    return render(
        request,
        "analytics/goals.html",
        {
            "goals": tasks,
        },
    )


@login_required
@require_http_methods(["GET"])
def goal_analytics_data(request, task_id):
    task = get_object_or_404(
        Task,
        pk=task_id,
        user_id=request.user.pk,
        is_measurable=True,
    )
    period = request.GET.get("period", "7")
    if period not in {"7", "30", "90", "all"}:
        period = "7"

    analytics = calculate_goal_analytics(
        user=request.user,
        task=task,
        period=period,
    )
    return JsonResponse(
        {
            "success": True,
            "analytics": analytics,
        }
    )
