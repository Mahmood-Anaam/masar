"""Login throttling stored in the database (no Redis on Wasmer Edge) — AUTH-06.

Five failures for the same e-mail or the same IP within 15 minutes lock that key for 15 minutes.
"""

from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from .models import LoginAttempt

MAX_FAILURES = 5
WINDOW = timedelta(minutes=15)
LOCK_DURATION = timedelta(minutes=15)


def _keys(email: str | None, ip: str | None) -> list[str]:
    keys = []
    if email and email.strip():
        keys.append(f"email:{email.strip().lower()}")
    if ip:
        keys.append(f"ip:{ip}")
    return keys


def is_locked(email: str | None, ip: str | None) -> bool:
    now = timezone.now()
    return LoginAttempt.objects.filter(key__in=_keys(email, ip), locked_until__gt=now).exists()


@transaction.atomic
def register_failure(email: str | None, ip: str | None) -> None:
    now = timezone.now()
    for key in _keys(email, ip):
        attempt, _ = LoginAttempt.objects.select_for_update().get_or_create(
            key=key, defaults={"failures": 0, "first_failure_at": now}
        )
        if now - attempt.first_failure_at > WINDOW:
            attempt.failures = 0
            attempt.first_failure_at = now
            attempt.locked_until = None
        attempt.failures += 1
        if attempt.failures >= MAX_FAILURES:
            attempt.locked_until = now + LOCK_DURATION
        attempt.save()


def reset(email: str | None, ip: str | None) -> None:
    LoginAttempt.objects.filter(key__in=_keys(email, ip)).delete()
