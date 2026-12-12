from django.urls import include, path
from django.conf import settings
from django.contrib.staticfiles.urls import staticfiles_urlpatterns


urlpatterns = [
    path("django/", include("accounts.urls")),
    path("django/tasks/", include("tasks.urls")),
    path("django/analytics/", include("analytics.urls")),
]

if settings.DEBUG:
    urlpatterns += staticfiles_urlpatterns()
