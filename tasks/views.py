import json
from datetime import date

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods
from django.shortcuts import render
from django.utils import timezone

from .forms import DailyProgressForm
from .models import DailyGoalProgress, Task
from .services import save_daily_progress


@login_required
@require_http_methods(["GET"])
def task_board(request):
    tasks = (
        Task.objects.filter(user_id=request.user.pk)
        .order_by("status", "due_date", "-created_at")
    )
    return render(
        request,
        "tasks/board.html",
        {
            "task_items": tasks,
            "today": date.today(),
        },
    )


@login_required
@csrf_protect
@require_http_methods(["POST"])
def toggle_regular_task(request, task_id):
    task = get_object_or_404(
        Task,
        pk=task_id,
        user_id=request.user.pk,
    )
    if task.is_measurable:
        return JsonResponse(
            {
                "success": False,
                "error": "Measurable tasks require daily quantity entry.",
            },
            status=400,
        )

    if task.status == "completed":
        task.status = "pending"
        task.completed_at = None
    else:
        task.status = "completed"
        task.completed_at = timezone.now()

    task.save(update_fields=["status", "completed_at"])
    return JsonResponse(
        {
            "success": True,
            "task": {
                "id": task.id,
                "status": task.status,
            },
        }
    )


def _json_payload(request):
    content_type = request.content_type or ""
    if "application/json" in content_type:
        try:
            return json.loads(request.body or "{}")
        except json.JSONDecodeError:
            return None
    return request.POST


def _progress_json(progress):
    return {
        "id": progress.id,
        "task_id": progress.task_id,
        "user_id": progress.user_id,
        "log_date": progress.log_date.isoformat(),
        "actual_value": str(progress.actual_value),
        "target_value_snapshot": str(progress.target_value_snapshot),
        "unit_snapshot": progress.unit_snapshot,
        "completion_percentage": str(progress.completion_percentage),
        "notes": progress.notes,
    }


@login_required
@csrf_protect
@require_http_methods(["POST", "PUT"])
def save_progress(request, task_id):
    task = get_object_or_404(Task, pk=task_id, user_id=request.user.pk)

    payload = _json_payload(request)
    if payload is None:
        return JsonResponse(
            {"success": False, "error": "Invalid JSON body."},
            status=400,
        )

    data = payload.copy() if hasattr(payload, "copy") else dict(payload)
    if "log_date" not in data or not data.get("log_date"):
        data["log_date"] = date.today().isoformat()

    form = DailyProgressForm(data)
    if not form.is_valid():
        return JsonResponse(
            {
                "success": False,
                "error": "Invalid progress input.",
                "errors": form.errors.get_json_data(),
            },
            status=400,
        )

    try:
        progress, created = save_daily_progress(
            task=task,
            user=request.user,
            log_date=form.cleaned_data["log_date"],
            actual_value=form.cleaned_data["actual_value"],
            notes=form.cleaned_data["notes"].strip(),
            mark_task_complete=(
                form.cleaned_data["mark_task_complete"]
                if "mark_task_complete" in data
                else None
            ),
        )
    except ValueError as exc:
        return JsonResponse(
            {"success": False, "error": str(exc)},
            status=400,
        )

    return JsonResponse(
        {
            "success": True,
            "created": created,
            "progress": _progress_json(progress),
        },
        status=201 if created else 200,
    )


@login_required
@require_http_methods(["GET"])
def progress_detail(request, task_id):
    task = get_object_or_404(Task, pk=task_id, user_id=request.user.pk)
    log_date = request.GET.get("log_date")

    progress_queryset = DailyGoalProgress.objects.filter(
        task=task,
        user_id=request.user.pk,
    )
    if log_date:
        try:
            parsed_date = date.fromisoformat(log_date)
        except ValueError:
            return JsonResponse(
                {"success": False, "error": "Invalid log_date."},
                status=400,
            )
        progress = progress_queryset.filter(log_date=parsed_date).first()
        if not progress:
            return JsonResponse(
                {"success": True, "progress": None, "status": "not_logged"},
            )
        return JsonResponse(
            {"success": True, "progress": _progress_json(progress)}
        )

    progress_rows = progress_queryset.order_by("-log_date")
    page_number = request.GET.get("page", "1")
    page_size = min(
        max(int(request.GET.get("page_size", "100")), 1),
        365,
    )
    paginator = Paginator(progress_rows, page_size)
    try:
        page = paginator.get_page(page_number)
    except ValueError:
        page = paginator.page(1)
    return JsonResponse(
        {
            "success": True,
            "progress": [
                _progress_json(progress)
                for progress in page.object_list
            ],
            "pagination": {
                "page": page.number,
                "pages": paginator.num_pages,
                "total": paginator.count,
                "page_size": page.paginator.per_page,
            },
        }
    )
