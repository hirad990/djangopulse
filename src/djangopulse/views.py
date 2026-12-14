from django.conf import settings
from django.http import HttpRequest, HttpResponseForbidden, JsonResponse
from django.shortcuts import render

from .store import store


def _allowed(request: HttpRequest) -> bool:
    if settings.DEBUG:
        return True
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated and user.is_staff)


def dashboard(request: HttpRequest):
    if not _allowed(request):
        return HttpResponseForbidden("DjangoPulse dashboard is restricted to DEBUG or staff users.")
    return render(request, "djangopulse/dashboard.html")


def metrics(request: HttpRequest):
    if not _allowed(request):
        return HttpResponseForbidden("DjangoPulse metrics are restricted to DEBUG or staff users.")
    return JsonResponse(store.snapshot())
