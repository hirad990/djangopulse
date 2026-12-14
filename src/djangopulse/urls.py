from django.urls import path

from . import views

app_name = "djangopulse"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/metrics/", views.metrics, name="metrics"),
    path("api/health/", views.health, name="health"),
    path("api/environment/", views.environment, name="environment"),
    path("api/routes/", views.routes, name="routes"),
    path("api/export.csv", views.export_csv, name="export"),
]
