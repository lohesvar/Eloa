from django.urls import path

from .views import goal_analytics, goal_analytics_data


urlpatterns = [
    path("", goal_analytics, name="django-goal-analytics"),
    path(
        "<int:task_id>/data/",
        goal_analytics_data,
        name="django-goal-analytics-data",
    ),
]
