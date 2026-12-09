"""Database configuration helpers.

Supabase exposes PostgreSQL through Supavisor. In *transaction* pooling mode (port 6543)
connections are shared between clients, so Django must not rely on server-side cursors or
prepared statements, and must not keep connections open between requests.
"""

from __future__ import annotations

from urllib.parse import unquote, urlparse

TRANSACTION_POOLER_PORT = 6543
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", ""}


def build_database_config(url: str) -> dict:
    """Return a Django ``DATABASES['default']`` dict for a ``postgresql://`` URL."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    port = parsed.port or 5432
    is_transaction_pooler = port == TRANSACTION_POOLER_PORT

    options: dict = {}
    if host not in LOCAL_HOSTS:
        options["sslmode"] = "require"
    if is_transaction_pooler:
        # psycopg 3: never create prepared statements (not supported by the pooler).
        options["prepare_threshold"] = None

    return {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(parsed.path.lstrip("/")),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": host,
        "PORT": port,
        "CONN_MAX_AGE": 0 if is_transaction_pooler else 60,
        "CONN_HEALTH_CHECKS": True,
        "DISABLE_SERVER_SIDE_CURSORS": is_transaction_pooler,
        "OPTIONS": options,
        "ATOMIC_REQUESTS": False,
    }
