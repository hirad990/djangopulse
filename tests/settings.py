SECRET_KEY = "djangopulse-tests-only-secret"
DEBUG = True
ROOT_URLCONF = "tests.urls"
ALLOWED_HOSTS = ["testserver", "localhost"]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "djangopulse",
]

MIDDLEWARE = []
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": []},
    }
]

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
DJANGOPULSE = {
    "ENABLED": True,
    "SLOW_REQUEST_MS": 0,
    "SAMPLE_RATE": 1.0,
    "MAX_EVENTS": 100,
    "TRACK_QUERIES": True,
}
