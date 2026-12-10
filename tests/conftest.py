"""Shared pytest fixtures."""

import pytest

from masar.accounts.auth_provider import FakeAuthProvider, get_auth_provider, reset_auth_provider
from masar.accounts.models import User, UserRole

PASSWORD = "Correct-horse-42"


@pytest.fixture
def fake_auth(settings) -> FakeAuthProvider:
    """A fresh in-memory identity provider for each test."""
    settings.MASAR_AUTH_PROVIDER = "fake"
    reset_auth_provider()
    provider = get_auth_provider()
    yield provider
    reset_auth_provider()


@pytest.fixture
def make_user(db):
    def factory(email="user@example.com", *, roles=("VIEWER",), language="ar", active=True,
                full_name="", uid=None):  # fmt: skip
        user = User.objects.create_user(
            email=email, full_name=full_name, preferred_language=language, is_active=active
        )
        if uid is not None:
            user.supabase_uid = uid
            user.save(update_fields=["supabase_uid"])
        for role in roles:
            UserRole.objects.create(user=user, role=role)
        return User.objects.get(pk=user.pk)

    return factory


@pytest.fixture
def registered_user(make_user, fake_auth):
    """A local user who has accepted the invitation (exists in the fake provider)."""

    def factory(email="user@example.com", **kwargs):
        uid = fake_auth.add_user(email, PASSWORD)
        return make_user(email, uid=uid, **kwargs)

    return factory


@pytest.fixture
def logged_in_client(client, make_user):
    user = make_user("viewer@example.com", roles=("VIEWER",))
    client.force_login(user)
    client.user = user
    return client


@pytest.fixture(autouse=True)
def _clear_cache():
    """The organization profile is cached per process; tests roll back the database."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()
