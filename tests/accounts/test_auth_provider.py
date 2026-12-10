"""Supabase Auth adapter (design §8) — HTTP contract verified with respx."""

import json
import uuid

import httpx
import pytest

from masar.accounts.auth_provider import (
    AuthSession,
    FakeAuthProvider,
    InvalidCredentials,
    InvalidToken,
    ProviderUnavailable,
    RateLimited,
    SupabaseAuthProvider,
    UserAlreadyRegistered,
    WeakPassword,
)

BASE = "https://proj.supabase.co"
ANON = "sb_publishable_anon"
SERVICE = "sb_secret_service"
UID = "1b4e28ba-2fa1-11d2-883f-0016d3cca427"
SESSION_BODY = {"access_token": "user-token", "user": {"id": UID, "email": "a@example.com"}}


@pytest.fixture
def provider():
    return SupabaseAuthProvider(BASE, ANON, SERVICE, timeout=2.0)


def body(route):
    return json.loads(route.calls.last.request.content)


def headers(route):
    return route.calls.last.request.headers


# --- success paths --------------------------------------------------------------------------


def test_sign_in(provider, respx_mock):
    route = respx_mock.post(f"{BASE}/auth/v1/token", params={"grant_type": "password"}).respond(
        200, json=SESSION_BODY
    )
    session = provider.sign_in("A@Example.com", "secret-pass-1")
    assert session == AuthSession(uuid.UUID(UID), "a@example.com", "user-token")
    assert body(route) == {"email": "a@example.com", "password": "secret-pass-1"}
    assert headers(route)["apikey"] == ANON
    assert "authorization" not in headers(route)


def test_send_password_reset(provider, respx_mock):
    route = respx_mock.post(f"{BASE}/auth/v1/recover").respond(200, json={})
    provider.send_password_reset("a@example.com", "https://masar.example/auth/confirm")
    assert (
        route.calls.last.request.url.params["redirect_to"] == "https://masar.example/auth/confirm"
    )
    assert body(route) == {"email": "a@example.com"}
    assert headers(route)["apikey"] == ANON


def test_invite_uses_service_key_in_apikey_header_only(provider, respx_mock):
    route = respx_mock.post(f"{BASE}/auth/v1/invite").respond(200, json={"id": UID})
    uid = provider.invite("new@example.com", "https://m/auth/confirm", {"full_name": "سارة"})
    assert uid == uuid.UUID(UID)
    assert headers(route)["apikey"] == SERVICE
    assert "authorization" not in headers(route)
    assert body(route) == {"email": "new@example.com", "data": {"full_name": "سارة"}}
    assert route.calls.last.request.url.params["redirect_to"] == "https://m/auth/confirm"


def test_verify_email_token(provider, respx_mock):
    route = respx_mock.post(f"{BASE}/auth/v1/verify").respond(200, json=SESSION_BODY)
    session = provider.verify_email_token("hash123", "recovery")
    assert session.access_token == "user-token"
    assert body(route) == {"type": "recovery", "token_hash": "hash123"}
    assert headers(route)["apikey"] == ANON


def test_verify_rejects_unknown_type(provider):
    with pytest.raises(InvalidToken):
        provider.verify_email_token("hash", "magiclink")


def test_update_password_uses_user_bearer_token(provider, respx_mock):
    route = respx_mock.put(f"{BASE}/auth/v1/user").respond(200, json={"id": UID})
    provider.update_password("user-token", "N3w-password-123")
    assert headers(route)["authorization"] == "Bearer user-token"
    assert headers(route)["apikey"] == ANON
    assert body(route) == {"password": "N3w-password-123"}


@pytest.mark.parametrize(("banned", "duration"), [(True, "876000h"), (False, "none")])
def test_set_banned(provider, respx_mock, banned, duration):
    route = respx_mock.put(f"{BASE}/auth/v1/admin/users/{UID}").respond(200, json={})
    provider.set_banned(uuid.UUID(UID), banned)
    assert body(route) == {"ban_duration": duration}
    assert headers(route)["apikey"] == SERVICE
    assert "authorization" not in headers(route)


def test_sign_out(provider, respx_mock):
    route = respx_mock.post(f"{BASE}/auth/v1/logout").respond(204)
    provider.sign_out("user-token")
    assert headers(route)["authorization"] == "Bearer user-token"


def test_sign_out_swallows_errors(provider, respx_mock):
    respx_mock.post(f"{BASE}/auth/v1/logout").mock(side_effect=httpx.ConnectError("down"))
    provider.sign_out("user-token")  # no exception


# --- error mapping ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "payload", "error"),
    [
        (400, {"error_code": "invalid_credentials", "msg": "Invalid login credentials"},
         InvalidCredentials),
        (400, {"error": "invalid_grant"}, InvalidCredentials),
        (401, {"msg": "nope"}, InvalidCredentials),
        (429, {"msg": "slow down"}, RateLimited),
        (500, {"msg": "boom"}, ProviderUnavailable),
        (503, {}, ProviderUnavailable),
    ],
)  # fmt: skip
def test_sign_in_error_mapping(provider, respx_mock, status, payload, error):
    respx_mock.post(f"{BASE}/auth/v1/token").respond(status, json=payload)
    with pytest.raises(error):
        provider.sign_in("a@example.com", "x")


@pytest.mark.parametrize(
    "exc", [httpx.ConnectError("down"), httpx.ReadTimeout("slow")], ids=["connect", "timeout"]
)
def test_network_errors_are_provider_unavailable(provider, respx_mock, exc):
    respx_mock.post(f"{BASE}/auth/v1/token").mock(side_effect=exc)
    with pytest.raises(ProviderUnavailable):
        provider.sign_in("a@example.com", "x")


@pytest.mark.parametrize(
    ("status", "payload"),
    [(403, {"error_code": "otp_expired"}), (404, {"error_code": "flow_state_not_found"}),
     (400, {"msg": "Token has expired or is invalid"})],
)  # fmt: skip
def test_verify_errors_are_invalid_token(provider, respx_mock, status, payload):
    respx_mock.post(f"{BASE}/auth/v1/verify").respond(status, json=payload)
    with pytest.raises(InvalidToken):
        provider.verify_email_token("hash", "invite")


def test_weak_password(provider, respx_mock):
    respx_mock.put(f"{BASE}/auth/v1/user").respond(
        422, json={"error_code": "weak_password", "msg": "Password is too weak"}
    )
    with pytest.raises(WeakPassword):
        provider.update_password("t", "short")


@pytest.mark.parametrize("code", ["email_exists", "user_already_exists"])
def test_invite_existing_user(provider, respx_mock, code):
    respx_mock.post(f"{BASE}/auth/v1/invite").respond(422, json={"error_code": code})
    with pytest.raises(UserAlreadyRegistered):
        provider.invite("a@example.com", "https://m/auth/confirm", {})


def test_unexpected_success_payload_is_provider_unavailable(provider, respx_mock):
    respx_mock.post(f"{BASE}/auth/v1/token").respond(200, json={"weird": True})
    with pytest.raises(ProviderUnavailable):
        provider.sign_in("a@example.com", "x")


def test_non_json_error_body(provider, respx_mock):
    respx_mock.post(f"{BASE}/auth/v1/token").respond(502, text="<html>bad gateway</html>")
    with pytest.raises(ProviderUnavailable):
        provider.sign_in("a@example.com", "x")


def test_secrets_not_in_exception_messages(provider, respx_mock):
    respx_mock.post(f"{BASE}/auth/v1/invite").respond(500, json={"msg": "boom"})
    with pytest.raises(ProviderUnavailable) as excinfo:
        provider.invite("a@example.com", "https://m/auth/confirm", {})
    assert SERVICE not in str(excinfo.value) and ANON not in str(excinfo.value)


def test_repr_hides_keys(provider):
    assert SERVICE not in repr(provider) and ANON not in repr(provider)


# --- fake provider ---------------------------------------------------------------------------


def test_fake_invite_verify_set_password_then_sign_in():
    fake = FakeAuthProvider()
    uid = fake.invite("New@Example.com", "https://m/auth/confirm", {})
    token_hash = fake.sent_emails[-1]["token_hash"]
    assert fake.sent_emails[-1]["type"] == "invite"
    session = fake.verify_email_token(token_hash, "invite")
    assert session.user_id == uid
    fake.update_password(session.access_token, "Valid-pass-123")
    assert fake.sign_in("new@example.com", "Valid-pass-123").user_id == uid
    with pytest.raises(InvalidToken):
        fake.verify_email_token(token_hash, "invite")  # single use


def test_fake_wrong_password_and_unknown_user():
    fake = FakeAuthProvider()
    fake.add_user("a@example.com", "Right-pass-123")
    with pytest.raises(InvalidCredentials):
        fake.sign_in("a@example.com", "wrong")
    with pytest.raises(InvalidCredentials):
        fake.sign_in("nobody@example.com", "x")


def test_fake_reset_email_for_unknown_user_sends_nothing():
    fake = FakeAuthProvider()
    fake.send_password_reset("nobody@example.com", "https://m/auth/confirm")
    assert fake.sent_emails == []


def test_fake_banned_user_cannot_sign_in():
    fake = FakeAuthProvider()
    uid = fake.add_user("a@example.com", "Right-pass-123")
    fake.set_banned(uid, True)
    with pytest.raises(InvalidCredentials):
        fake.sign_in("a@example.com", "Right-pass-123")
    fake.set_banned(uid, False)
    assert fake.sign_in("a@example.com", "Right-pass-123").user_id == uid


def test_fake_duplicate_invite_and_weak_password_and_outage():
    fake = FakeAuthProvider()
    uid = fake.invite("a@example.com", "u", {})
    assert fake.invite("a@example.com", "u", {}) == uid  # unconfirmed: invitation re-sent
    assert len(fake.sent_emails) == 2
    fake.add_user("done@example.com", "Valid-pass-123")
    with pytest.raises(UserAlreadyRegistered):
        fake.invite("done@example.com", "u", {})
    session = fake.verify_email_token(fake.sent_emails[-1]["token_hash"], "invite")
    with pytest.raises(WeakPassword):
        fake.update_password(session.access_token, "short")
    with pytest.raises(InvalidToken):
        fake.update_password("bad-token", "Valid-pass-123")
    fake.available = False
    with pytest.raises(ProviderUnavailable):
        fake.sign_in("a@example.com", "x")
    fake.sign_out("anything")  # never raises
