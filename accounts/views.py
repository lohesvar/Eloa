from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .forms import LegacyLoginForm


@require_http_methods(["GET", "POST"])
def django_login(request):
    if request.user.is_authenticated:
        return redirect("django-task-board")

    form = LegacyLoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = authenticate(
            request=request,
            username=form.cleaned_data["username"].strip(),
            password=form.cleaned_data["password"],
        )
        if user is not None:
            login(
                request,
                user,
                backend="accounts.backends.LegacyUserBackend",
            )
            next_url = request.GET.get("next")
            if next_url and next_url.startswith("/django/"):
                return redirect(next_url)
            return redirect("django-task-board")
        form.add_error(
            None,
            "Invalid username or password.",
        )

    return render(
        request,
        "accounts/login.html",
        {"form": form},
    )


@login_required
@require_http_methods(["POST"])
def django_logout(request):
    logout(request)
    return redirect("django-login")


@require_http_methods(["GET"])
def django_health(request):
    return JsonResponse(
        {
            "status": "ok",
            "application": "django",
        }
    )
