"""Database-backed login throttling (AUTH-06)."""

from datetime import timedelta

import pytest
from django.utils import timezone

from masar.accounts import throttle
from masar.accounts.models import LoginAttempt

pytestmark = pytest.mark.django_db


@pytest.fixture
def clock(monkeypatch):
    state = {"now": timezone.now()}
    monkeypatch.setattr(throttle.timezone, "now", lambda: state["now"])
    return state


def fail(times, email="a@example.com", ip="10.0.0.1"):
    for _ in range(times):
        throttle.register_failure(email, ip)


def test_locks_after_five_failures_by_email(clock):
    fail(4, ip=None)
    assert not throttle.is_locked("a@example.com", None)
    fail(1, ip=None)
    assert throttle.is_locked("A@Example.com", "10.9.9.9")


def test_locks_after_five_failures_by_ip(clock):
    for index in range(5):
        throttle.register_failure(f"user{index}@example.com", "10.0.0.7")
    assert throttle.is_locked("someone-else@example.com", "10.0.0.7")
    assert not throttle.is_locked("someone-else@example.com", "10.0.0.8")


def test_window_expiry_resets_count(clock):
    fail(4)
    clock["now"] += timedelta(minutes=16)
    fail(1)
    assert not throttle.is_locked("a@example.com", "10.0.0.1")
    assert LoginAttempt.objects.get(key="email:a@example.com").failures == 1


def test_lock_expires(clock):
    fail(5)
    assert throttle.is_locked("a@example.com", "10.0.0.1")
    clock["now"] += timedelta(minutes=15, seconds=1)
    assert not throttle.is_locked("a@example.com", "10.0.0.1")


def test_reset_clears_email_and_ip(clock):
    fail(3)
    throttle.reset("a@example.com", "10.0.0.1")
    assert not LoginAttempt.objects.exists()


def test_empty_email_is_ignored(clock):
    fail(10, email="", ip=None)
    assert not LoginAttempt.objects.exists()
