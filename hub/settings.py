import os
from pathlib import Path
E = os.environ.get
BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = E("DEBUG", "1") == "1"
SECRET_KEY = E("SECRET_KEY") or ("dev-only-key" if DEBUG else None)
ALLOWED_HOSTS = E("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
INSTALLED_APPS = ["django.contrib." + a for a in ("admin", "auth", "contenttypes", "sessions", "messages", "staticfiles")] + ["core"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django.contrib.messages.middleware.MessageMiddleware",
    "core.views.ProfileMiddleware"]
ROOT_URLCONF, WSGI_APPLICATION = "hub.urls", "hub.wsgi.application"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True, "OPTIONS": {"context_processors": [
    "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
    "django.contrib.messages.context_processors.messages", "core.views.banners"]}}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
USE_TZ, TIME_ZONE = True, "UTC"
STATIC_URL, STATIC_ROOT = "static/", BASE_DIR / "static"
LOGIN_REDIRECT_URL, LOGOUT_REDIRECT_URL = "/dashboard/", "/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
EMAIL_BACKEND = "django.core.mail.backends." + ("smtp.EmailBackend" if E("EMAIL_HOST") else "console.EmailBackend")
EMAIL_HOST, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD = E("EMAIL_HOST", ""), E("EMAIL_USER", ""), E("EMAIL_PASSWORD", "")
EMAIL_PORT, EMAIL_USE_TLS = 587, True
DEFAULT_FROM_EMAIL = E("EMAIL_FROM", "noreply@example.com")
STRIPE_KEY = E("STRIPE_SECRET_KEY", "")
RAZORPAY_ID, RAZORPAY_SECRET = E("RAZORPAY_KEY_ID", ""), E("RAZORPAY_KEY_SECRET", "")
USD_INR = int(E("USD_INR", "85"))
CLAUDE_MODEL = E("ANTHROPIC_MODEL", "claude-sonnet-5-6")
