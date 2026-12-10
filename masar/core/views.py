"""Operational endpoints."""

import logging

import httpx
from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.db import DatabaseError, connection
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from .permissions import Action, can

logger = logging.getLogger(__name__)


def _database_status() -> str:
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return "ok"
    except DatabaseError:
        logger.exception("Health check: database unreachable")
        return "error"


def _supabase_auth_status() -> str:
    if not settings.SUPABASE_URL:
        return "not_configured"
    try:
        response = httpx.get(
            f"{settings.SUPABASE_URL}/auth/v1/health",
            headers={"apikey": settings.SUPABASE_ANON_KEY},
            timeout=3.0,
        )
        return "ok" if response.status_code == 200 else "error"
    except httpx.HTTPError:
        logger.exception("Health check: Supabase Auth unreachable")
        return "error"


@login_not_required
@never_cache
@require_GET
def health(request):
    database = _database_status()
    supabase_auth = _supabase_auth_status()
    healthy = database == "ok" and supabase_auth in {"ok", "not_configured"}
    body = {
        "status": "ok" if healthy else "degraded",
        "database": database,
        "supabase_auth": supabase_auth,
        "version": settings.MASAR_VERSION,
    }
    return JsonResponse(body, status=200 if database == "ok" else 503)


def home(request):
    """Landing page. Replaced by the dashboard in milestone M5.

    Administrators see the setup checklist until the installation is ready (ORG-03)."""
    steps = None
    if can(request.user, Action.MANAGE_ORGANIZATION):
        from masar.organization.setup import setup_status

        steps = setup_status()
        if all(step.done for step in steps):
            steps = None
    return render(request, "core/home.html", {"setup_steps": steps})


CRITICALITY_SAMPLES = [
    ("critical", "Critical"),
    ("high", "High"),
    ("medium", "Medium"),
    ("low", "Low"),
    ("none", "Non-time-critical"),
    ("unclassified", "Unclassified"),
]


@login_not_required
def styleguide(request):
    """Living design-system reference. Only available when DEBUG is on."""
    if not settings.DEBUG:
        raise Http404
    return render(request, "core/styleguide.html", {"criticality_samples": CRITICALITY_SAMPLES})
