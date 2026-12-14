from django.urls import path

from . import views

app_name = "djangopulse"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/metrics/", views.metrics, name="metrics"),
]
