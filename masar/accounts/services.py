"""Account use cases: authorization, transaction and audit in one place (design §4.1)."""

from __future__ import annotations

from django.contrib.auth import login, logout
from django.db import transaction

from masar.audit.models import AuditAction
from masar.audit.services import client_ip, record

from . import throttle
from .auth_provider import (
    AuthError,
    InvalidCredentials,
    ProviderUnavailable,
    RateLimited,
    get_auth_provider,
)
from .models import User

MODEL_BACKEND = "django.contrib.auth.backends.ModelBackend"


class SignInError(Exception):
    """``code`` is one of: invalid, locked, unavailable."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _fail(request, email: str, reason: str, *, count: bool) -> None:
    if count:
        throttle.register_failure(email, client_ip(request))
    record(
        AuditAction.LOGIN_FAILED,
        changes={"reason": reason, "email": email},
        request=request,
        object_repr=email,
    )


def _find_local_user(session) -> User | None:
    """Match the Supabase identity to a Masar user; link the UID on first sign-in."""
    user = User.objects.filter(supabase_uid=session.user_id).first()
    if user is None:
        user = User.objects.filter(email__iexact=session.email, supabase_uid__isnull=True).first()
        if user is not None:
            user.supabase_uid = session.user_id
            user.save(update_fields=["supabase_uid"])
    return user


def sign_in(request, email: str, password: str) -> User:
    email = email.strip().lower()
    ip = client_ip(request)
    if throttle.is_locked(email, ip):
        _fail(request, email, "locked", count=False)
        raise SignInError("locked")
    try:
        session = get_auth_provider().sign_in(email, password)
    except InvalidCredentials:
        _fail(request, email, "invalid", count=True)
        raise SignInError("invalid") from None
    except (ProviderUnavailable, RateLimited, AuthError):
        _fail(request, email, "unavailable", count=False)
        raise SignInError("unavailable") from None

    get_auth_provider().sign_out(session.access_token)  # Django's session is authoritative

    # Failures are recorded outside the transaction so their audit rows are never rolled back.
    user = _find_local_user(session)
    if user is None or not user.is_active:
        _fail(request, email, "no_local_user" if user is None else "inactive", count=True)
        raise SignInError("invalid")
    with transaction.atomic():
        login(request, user, backend=MODEL_BACKEND)
        throttle.reset(email, ip)
        record(AuditAction.LOGIN, actor=user, request=request)
    return user


def sign_out(request) -> None:
    user = request.user if request.user.is_authenticated else None
    if user is not None:
        record(AuditAction.LOGOUT, actor=user, request=request)
    logout(request)
