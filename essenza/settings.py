import os, secrets
from pathlib import Path
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
def env_list(name, default=""): return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]
DEBUG = os.getenv("DEBUG", "0") == "1"
SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)  # set SECRET_KEY in production
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver,.onrender.com,.railway.app,.pythonanywhere.com")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")  # e.g. https://yourdomain.com
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.getenv("HTTPS", "0") == "1"  # set HTTPS=1 once your site runs on https
INSTALLED_APPS = ["django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
                  "django.contrib.messages", "django.contrib.staticfiles", "django.contrib.humanize", "shop"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
              "django.contrib.auth.middleware.AuthenticationMiddleware", "shop.middleware.AuthGuard",
              "whitenoise.middleware.WhiteNoiseMiddleware", "django.middleware.common.CommonMiddleware",
              "django.middleware.csrf.CsrfViewMiddleware", "django.contrib.messages.middleware.MessageMiddleware"]
ROOT_URLCONF = "essenza.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
              "OPTIONS": {"context_processors": ["django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
                                                 "django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "essenza.wsgi.application"
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": os.getenv("DB_PATH", str(BASE_DIR / "store.sqlite3"))}}
TIME_ZONE, USE_TZ = "Asia/Kolkata", True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL, STATIC_ROOT = "/static/", BASE_DIR / "staticfiles"
WHITENOISE_ROOT = BASE_DIR / "public"   # your original HTML/CSS/images are served from the site root, unchanged
WHITENOISE_INDEX_FILE = True
DATA_UPLOAD_MAX_MEMORY_SIZE = 65536
CSRF_FAILURE_VIEW = "shop.views.csrf_failed"
WHITENOISE_MAX_AGE = 0
def _no_cache(headers, path, url):   # browsers must always re-check pages, CSS and JS, so a new version is never hidden by an old cached copy
    if str(path).endswith((".js", ".css", ".html")): headers["Cache-Control"] = "no-cache"
WHITENOISE_ADD_HEADERS_FUNCTION = _no_cache
LOGGING = {"version": 1, "disable_existing_loggers": False, "handlers": {"console": {"class": "logging.StreamHandler"}},
           "root": {"handlers": ["console"], "level": "WARNING"}}   # errors are always printed in the terminal running the server
