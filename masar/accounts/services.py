"""Account use cases: authorization, transaction and audit in one place (design §4.1)."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta

from django.conf import settings
from django.contrib.auth import login, logout
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from masar.audit.models import AuditAction
from masar.audit.services import client_ip, record
from masar.core.permissions import Action, Role, can

from . import throttle
from .auth_provider import (
    EMAIL_TOKEN_TYPES,
    AuthError,
    InvalidCredentials,
    InvalidToken,
    ProviderUnavailable,
    RateLimited,
    UserAlreadyRegistered,
    WeakPassword,
    get_auth_provider,
)
from .models import User, UserRole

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


# --- Password flows ----------------------------------------------------------------------------

PENDING_KEY = "masar_pending_password"
PENDING_LIFETIME = timedelta(minutes=15)


class PasswordFlowError(Exception):
    """``code``: invalid_link, expired, unavailable, weak, wrong_current."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def confirm_url(request=None) -> str:
    """Absolute URL of the e-mail confirmation endpoint (matches the Supabase templates)."""
    base = settings.MASAR_SITE_URL.rstrip("/")
    path = reverse("auth_confirm")
    if base:
        return base + path
    return request.build_absolute_uri(path)


def request_password_reset(request, email: str) -> None:
    """Send a reset e-mail only to an active Masar user; the caller always shows the same
    message (no account enumeration)."""
    email = email.strip().lower()
    record(
        AuditAction.PASSWORD_RESET_REQUESTED,
        changes={"email_sha256": hashlib.sha256(email.encode()).hexdigest()},
        request=request,
    )
    if not User.objects.filter(email__iexact=email, is_active=True).exists():
        return
    try:
        get_auth_provider().send_password_reset(email, confirm_url(request))
    except AuthError:
        raise PasswordFlowError("unavailable") from None


def confirm_email_token(request, token_hash: str, token_type: str) -> User:
    if not token_hash or token_type not in EMAIL_TOKEN_TYPES:
        raise PasswordFlowError("invalid_link")
    try:
        session = get_auth_provider().verify_email_token(token_hash, token_type)
    except InvalidToken:
        raise PasswordFlowError("invalid_link") from None
    except AuthError:
        raise PasswordFlowError("unavailable") from None
    user = (
        User.objects.filter(supabase_uid=session.user_id).first()
        or User.objects.filter(email__iexact=session.email, supabase_uid__isnull=True).first()
    )
    if user is None or not user.is_active:
        get_auth_provider().sign_out(session.access_token)
        raise PasswordFlowError("invalid_link")
    request.session[PENDING_KEY] = {
        "user_id": user.pk,
        "uid": str(session.user_id),
        "access_token": session.access_token,
        "purpose": token_type,
        "expires": (timezone.now() + PENDING_LIFETIME).isoformat(),
    }
    return user


def pending_password_user(request) -> User | None:
    """The user allowed to set a password now, or None (missing or expired state)."""
    pending = request.session.get(PENDING_KEY)
    if not pending:
        return None
    if datetime.fromisoformat(pending["expires"]) <= timezone.now():
        request.session.pop(PENDING_KEY, None)
        return None
    return User.objects.filter(pk=pending["user_id"], is_active=True).first()


def set_password(request, new_password: str) -> User:
    user = pending_password_user(request)
    if user is None:
        raise PasswordFlowError("expired")
    pending = request.session[PENDING_KEY]
    provider = get_auth_provider()
    try:
        provider.update_password(pending["access_token"], new_password)
    except WeakPassword:
        raise PasswordFlowError("weak") from None
    except InvalidToken:
        request.session.pop(PENDING_KEY, None)
        raise PasswordFlowError("expired") from None
    except AuthError:
        raise PasswordFlowError("unavailable") from None
    provider.sign_out(pending["access_token"])
    request.session.pop(PENDING_KEY, None)
    with transaction.atomic():
        if user.supabase_uid is None:
            user.supabase_uid = uuid.UUID(pending["uid"])
            user.save(update_fields=["supabase_uid"])
        login(request, user, backend=MODEL_BACKEND)
        record(
            AuditAction.PASSWORD_SET,
            actor=user,
            obj=user,
            changes={"purpose": pending["purpose"]},
            request=request,
        )
    return user


def change_password(request, current_password: str, new_password: str) -> None:
    user = request.user
    provider = get_auth_provider()
    try:
        session = provider.sign_in(user.email, current_password)
    except InvalidCredentials:
        raise PasswordFlowError("wrong_current") from None
    except AuthError:
        raise PasswordFlowError("unavailable") from None
    try:
        provider.update_password(session.access_token, new_password)
    except WeakPassword:
        raise PasswordFlowError("weak") from None
    except AuthError:
        raise PasswordFlowError("unavailable") from None
    finally:
        provider.sign_out(session.access_token)
    record(AuditAction.PASSWORD_CHANGED, actor=user, obj=user, request=request)


# --- User management (ADMIN) --------------------------------------------------------------------


class UserManagementError(Exception):
    """``code``: duplicate, already_registered, unavailable, last_admin, already_active."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _require(actor, action: Action) -> None:
    if not can(actor, action):
        raise PermissionDenied


def _snapshot(user: User) -> dict:
    return {
        "full_name": user.full_name,
        "org_unit": user.org_unit.code if user.org_unit_id else None,
        "roles": sorted(user.role_assignments.values_list("role", flat=True)),
        "preferred_language": user.preferred_language,
        "is_active": user.is_active,
    }


def _set_roles(user: User, roles) -> None:
    user.role_assignments.exclude(role__in=roles).delete()
    for role in roles:
        UserRole.objects.get_or_create(user=user, role=role)
    user.__dict__.pop("roles", None)  # reset cached_property


def _other_active_admins(user: User) -> bool:
    return (
        User.objects.filter(is_active=True, role_assignments__role=Role.ADMIN)
        .exclude(pk=user.pk)
        .exists()
    )


def invite_user(
    actor, *, email: str, full_name: str, roles, language: str, org_unit=None, request=None
) -> User:
    _require(actor, Action.MANAGE_USERS)
    email = email.strip().lower()
    if User.objects.filter(email__iexact=email).exists():
        raise UserManagementError("duplicate")
    with transaction.atomic():
        user = User.objects.create_user(
            email=email, full_name=full_name.strip(), preferred_language=language, org_unit=org_unit
        )
        _set_roles(user, roles)
        try:
            uid = get_auth_provider().invite(email, confirm_url(request), {"full_name": full_name})
        except UserAlreadyRegistered:
            transaction.set_rollback(True)
            raise UserManagementError("already_registered") from None
        except AuthError:
            transaction.set_rollback(True)
            raise UserManagementError("unavailable") from None
        user.supabase_uid = uid
        user.save(update_fields=["supabase_uid"])
        record(
            AuditAction.USER_INVITED,
            actor=actor,
            obj=user,
            changes={
                "roles": sorted(roles),
                "preferred_language": language,
                "org_unit": org_unit.code if org_unit else None,
            },
            request=request,
        )
    return user


def resend_invite(actor, user: User, request=None) -> None:
    _require(actor, Action.MANAGE_USERS)
    try:
        get_auth_provider().invite(user.email, confirm_url(request), {"full_name": user.full_name})
    except UserAlreadyRegistered:
        raise UserManagementError("already_active") from None
    except AuthError:
        raise UserManagementError("unavailable") from None
    record(
        AuditAction.USER_INVITED, actor=actor, obj=user, changes={"resent": True}, request=request
    )


_UNCHANGED = object()


def update_user(
    actor,
    user: User,
    *,
    full_name: str,
    roles,
    language: str,
    org_unit=_UNCHANGED,
    request=None,
) -> User:
    _require(actor, Action.MANAGE_USERS)
    if Role.ADMIN not in roles and user.has_role(Role.ADMIN) and not _other_active_admins(user):
        raise UserManagementError("last_admin")
    with transaction.atomic():
        before = _snapshot(user)
        user.full_name = full_name.strip()
        user.preferred_language = language
        fields = ["full_name", "preferred_language"]
        if org_unit is not _UNCHANGED:
            user.org_unit = org_unit
            fields.append("org_unit")
        user.save(update_fields=fields)
        _set_roles(user, roles)
        record(
            AuditAction.USER_UPDATED,
            actor=actor,
            obj=user,
            changes={"before": before, "after": _snapshot(user)},
            request=request,
        )
    return user


def _set_active(actor, user: User, active: bool, request=None) -> None:
    _require(actor, Action.MANAGE_USERS)
    if not active and user.has_role(Role.ADMIN) and not _other_active_admins(user):
        raise UserManagementError("last_admin")
    if user.supabase_uid is not None:
        try:
            get_auth_provider().set_banned(user.supabase_uid, not active)
        except AuthError:
            raise UserManagementError("unavailable") from None
    with transaction.atomic():
        user.is_active = active
        user.save(update_fields=["is_active"])
        record(
            AuditAction.USER_REACTIVATED if active else AuditAction.USER_DEACTIVATED,
            actor=actor,
            obj=user,
            request=request,
        )


def deactivate_user(actor, user: User, request=None) -> None:
    _set_active(actor, user, False, request)


def reactivate_user(actor, user: User, request=None) -> None:
    _set_active(actor, user, True, request)


def update_profile(user: User, *, full_name: str, language: str, request=None) -> User:
    before = _snapshot(user)
    user.full_name = full_name.strip()
    user.preferred_language = language
    user.save(update_fields=["full_name", "preferred_language"])
    record(
        AuditAction.USER_UPDATED,
        actor=user,
        obj=user,
        changes={"before": before, "after": _snapshot(user), "self_service": True},
        request=request,
    )
    return user
