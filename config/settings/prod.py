"""Production settings (Wasmer Edge). Fails fast when required secrets are missing."""

from .base import *  # noqa: F403
from .base import LOGGING, env

DEBUG = False
SECRET_KEY = env.str("DJANGO_SECRET_KEY")  # no default: ImproperlyConfigured if missing
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
MASAR_AUTH_PROVIDER = "supabase"  # never the in-memory fake in production

# HTTPS everywhere (Wasmer terminates TLS and forwards the original scheme).
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_CONTENT_TYPE_NOSNIFF = True

# Static files are served by WhiteNoise straight from the app's static directories, so the
# deployment does not depend on a collectstatic step (the Wasmer build may not have the
# production secrets). Revisit (manifest storage + long cache) once the build is verified.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = True
WHITENOISE_MAX_AGE = 3600

LOGGING["root"]["level"] = env.str("LOG_LEVEL", default="INFO")

# HSTS preload is a commitment for the whole registrable domain and cannot apply to a
# shared *.wasmer.app subdomain; enable it only on an organization-owned domain.
SILENCED_SYSTEM_CHECKS = ["security.W021"]
