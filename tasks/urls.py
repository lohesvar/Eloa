from django.urls import path

from .views import (
    progress_detail,
    save_progress,
    task_board,
    toggle_regular_task,
)


urlpatterns = [
    path("", task_board, name="django-task-board"),
    path(
        "<int:task_id>/toggle/",
        toggle_regular_task,
        name="django-task-toggle",
    ),
    path(
        "<int:task_id>/progress/",
        save_progress,
        name="daily-progress-save",
    ),
    path(
        "<int:task_id>/progress/history/",
        progress_detail,
        name="daily-progress-detail",
    ),
]
