"""Identity provider adapter (design §8).

Masar talks to Supabase Auth only from the server. Supabase keys travel in the ``apikey``
header; ``Authorization: Bearer`` carries only a user's own access token. Tokens never reach the
browser: after Supabase verifies a user, Django's session takes over.

``FakeAuthProvider`` implements the same protocol in memory for tests and local development.
"""

from __future__ import annotations

import secrets
import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Literal, Protocol

import httpx
from django.conf import settings

TokenType = Literal["recovery", "invite"]
EMAIL_TOKEN_TYPES = ("recovery", "invite")
BAN_FOREVER = "876000h"


@dataclass(frozen=True)
class AuthSession:
    user_id: uuid.UUID
    email: str
    access_token: str = field(repr=False)


class AuthError(Exception):
    """Base class; messages never contain keys or tokens."""


class InvalidCredentials(AuthError):
    pass


class InvalidToken(AuthError):
    pass


class WeakPassword(AuthError):
    pass


class RateLimited(AuthError):
    pass


class ProviderUnavailable(AuthError):
    pass


class UserAlreadyRegistered(AuthError):
    pass


class AuthProvider(Protocol):
    def sign_in(self, email: str, password: str) -> AuthSession: ...
    def send_password_reset(self, email: str, redirect_to: str) -> None: ...
    def invite(self, email: str, redirect_to: str, data: dict) -> uuid.UUID: ...
    def verify_email_token(self, token_hash: str, token_type: str) -> AuthSession: ...
    def update_password(self, access_token: str, new_password: str) -> None: ...
    def set_banned(self, user_id: uuid.UUID, banned: bool) -> None: ...
    def sign_out(self, access_token: str) -> None: ...


# --- Supabase ---------------------------------------------------------------------------------


class SupabaseAuthProvider:
    def __init__(self, base_url: str, anon_key: str, service_key: str, timeout: float = 8.0):
        self._base = base_url.rstrip("/") + "/auth/v1"
        self._anon = anon_key
        self._service = service_key
        self._timeout = timeout

    def __repr__(self) -> str:
        return f"SupabaseAuthProvider({self._base!r})"

    # Public API -------------------------------------------------------------------------------

    def sign_in(self, email: str, password: str) -> AuthSession:
        data = self._call(
            "POST",
            "/token",
            params={"grant_type": "password"},
            json={"email": email.strip().lower(), "password": password},
            context="sign_in",
        )
        return self._session(data)

    def send_password_reset(self, email: str, redirect_to: str) -> None:
        self._call(
            "POST",
            "/recover",
            params={"redirect_to": redirect_to},
            json={"email": email.strip().lower()},
            context="recover",
        )

    def invite(self, email: str, redirect_to: str, data: dict) -> uuid.UUID:
        payload = self._call(
            "POST",
            "/invite",
            params={"redirect_to": redirect_to},
            json={"email": email.strip().lower(), "data": data},
            key=self._service,
            context="invite",
        )
        try:
            return uuid.UUID(payload["id"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ProviderUnavailable("Unexpected response from the identity service.") from exc

    def verify_email_token(self, token_hash: str, token_type: str) -> AuthSession:
        if token_type not in EMAIL_TOKEN_TYPES:
            raise InvalidToken("Unsupported link type.")
        data = self._call(
            "POST",
            "/verify",
            json={"type": token_type, "token_hash": token_hash},
            context="verify",
        )
        return self._session(data)

    def update_password(self, access_token: str, new_password: str) -> None:
        self._call(
            "PUT",
            "/user",
            json={"password": new_password},
            bearer=access_token,
            context="update_password",
        )

    def set_banned(self, user_id: uuid.UUID, banned: bool) -> None:
        self._call(
            "PUT",
            f"/admin/users/{user_id}",
            json={"ban_duration": BAN_FOREVER if banned else "none"},
            key=self._service,
            context="admin",
        )

    def sign_out(self, access_token: str) -> None:
        try:
            self._call("POST", "/logout", bearer=access_token, context="logout")
        except AuthError:
            pass  # best effort: the Django session is what matters

    # Internals --------------------------------------------------------------------------------

    def _call(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        key: str | None = None,
        bearer: str | None = None,
        context: str,
    ) -> dict:
        headers = {"apikey": key or self._anon, "Content-Type": "application/json"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        try:
            response = httpx.request(
                method,
                self._base + path,
                params=params,
                json=json,
                headers=headers,
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ProviderUnavailable("The identity service is unreachable.") from exc
        if response.status_code < 400:
            if not response.content:
                return {}
            try:
                return response.json()
            except ValueError as exc:
                raise ProviderUnavailable("Unexpected response from the identity service.") from exc
        raise self._error(response, context)

    @staticmethod
    def _error(response: httpx.Response, context: str) -> AuthError:
        try:
            payload = response.json()
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        code = str(payload.get("error_code") or payload.get("error") or "")
        status = response.status_code
        if status == 429:
            return RateLimited("Too many requests to the identity service.")
        if status >= 500:
            return ProviderUnavailable("The identity service is temporarily unavailable.")
        if code == "weak_password":
            return WeakPassword("The password does not meet the security policy.")
        if code in {"email_exists", "user_already_exists"}:
            return UserAlreadyRegistered("This e-mail is already registered.")
        if context == "verify":
            return InvalidToken("The link is invalid or has expired.")
        if context in {"update_password", "logout"} and status in {401, 403}:
            return InvalidToken("The session has expired.")
        if context == "sign_in" and status in {400, 401, 403}:
            return InvalidCredentials("Invalid e-mail or password.")
        return ProviderUnavailable(f"Identity service error ({status}).")

    @staticmethod
    def _session(data: dict) -> AuthSession:
        try:
            user = data["user"]
            return AuthSession(uuid.UUID(user["id"]), user["email"].lower(), data["access_token"])
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise ProviderUnavailable("Unexpected response from the identity service.") from exc


# --- Fake (tests and local development) -------------------------------------------------------

MIN_FAKE_PASSWORD = 12


class FakeAuthProvider:
    """In-memory identity provider that mimics Supabase's behaviour."""

    def __init__(self) -> None:
        self.users: dict[str, dict] = {}  # email -> {"id", "password", "banned"}
        self.sent_emails: list[dict] = []  # {"type", "email", "token_hash", "redirect_to"}
        self._tokens: dict[str, tuple[str, str]] = {}  # token_hash -> (email, type)
        self._sessions: dict[str, str] = {}  # access_token -> email
        self.available = True

    def _ensure_available(self) -> None:
        if not self.available:
            raise ProviderUnavailable("The identity service is temporarily unavailable.")

    def add_user(self, email: str, password: str | None = None) -> uuid.UUID:
        uid = uuid.uuid4()
        self.users[email.lower()] = {"id": uid, "password": password, "banned": False}
        return uid

    def _new_session(self, email: str) -> AuthSession:
        token = secrets.token_urlsafe(16)
        self._sessions[token] = email
        return AuthSession(self.users[email]["id"], email, token)

    def _send(self, email: str, token_type: str, redirect_to: str) -> None:
        token_hash = secrets.token_urlsafe(16)
        self._tokens[token_hash] = (email, token_type)
        self.sent_emails.append(
            {
                "type": token_type,
                "email": email,
                "token_hash": token_hash,
                "redirect_to": redirect_to,
            }
        )

    def sign_in(self, email: str, password: str) -> AuthSession:
        self._ensure_available()
        email = email.strip().lower()
        user = self.users.get(email)
        if not user or user["banned"] or user["password"] is None or user["password"] != password:
            raise InvalidCredentials("Invalid e-mail or password.")
        return self._new_session(email)

    def send_password_reset(self, email: str, redirect_to: str) -> None:
        self._ensure_available()
        email = email.strip().lower()
        if email in self.users:
            self._send(email, "recovery", redirect_to)

    def invite(self, email: str, redirect_to: str, data: dict) -> uuid.UUID:
        self._ensure_available()
        email = email.strip().lower()
        if email in self.users:
            if self.users[email]["password"] is not None:
                raise UserAlreadyRegistered("This e-mail is already registered.")
            self._send(email, "invite", redirect_to)  # unconfirmed: re-send the invitation
            return self.users[email]["id"]
        uid = self.add_user(email)
        self._send(email, "invite", redirect_to)
        return uid

    def verify_email_token(self, token_hash: str, token_type: str) -> AuthSession:
        self._ensure_available()
        entry = self._tokens.pop(token_hash, None)
        if entry is None or entry[1] != token_type or token_type not in EMAIL_TOKEN_TYPES:
            raise InvalidToken("The link is invalid or has expired.")
        return self._new_session(entry[0])

    def update_password(self, access_token: str, new_password: str) -> None:
        self._ensure_available()
        email = self._sessions.get(access_token)
        if email is None:
            raise InvalidToken("The session has expired.")
        if len(new_password) < MIN_FAKE_PASSWORD:
            raise WeakPassword("The password does not meet the security policy.")
        self.users[email]["password"] = new_password

    def set_banned(self, user_id: uuid.UUID, banned: bool) -> None:
        self._ensure_available()
        for user in self.users.values():
            if user["id"] == user_id:
                user["banned"] = banned

    def sign_out(self, access_token: str) -> None:
        self._sessions.pop(access_token, None)


# --- Selection --------------------------------------------------------------------------------


@lru_cache(maxsize=1)
def get_auth_provider() -> AuthProvider:
    """The configured provider (one instance per process)."""
    if settings.MASAR_AUTH_PROVIDER == "supabase":
        return SupabaseAuthProvider(
            settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY, settings.SUPABASE_SERVICE_ROLE_KEY
        )
    return FakeAuthProvider()


def reset_auth_provider() -> None:
    get_auth_provider.cache_clear()
