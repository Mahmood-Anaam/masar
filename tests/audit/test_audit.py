"""Append-only audit log (AUD-01..03)."""

import pytest
from django.contrib import admin
from django.test import RequestFactory

from masar.accounts.models import User
from masar.audit.models import AuditAction, AuditEvent, AuditEventImmutableError
from masar.audit.services import client_ip, record

pytestmark = pytest.mark.django_db


@pytest.fixture
def actor():
    return User.objects.create_user(email="admin@example.com", full_name="مدير النظام")


def test_record_stores_actor_object_and_request_metadata(actor):
    target = User.objects.create_user(email="owner@example.com")
    request = RequestFactory().post("/", HTTP_USER_AGENT="Mozilla/5.0", REMOTE_ADDR="10.0.0.5")
    event = record(
        AuditAction.USER_INVITED, actor=actor, obj=target, changes={"roles": ["OWNER"]},
        request=request,
    )  # fmt: skip
    event.refresh_from_db()
    assert event.actor == actor
    assert event.actor_email == "admin@example.com"
    assert event.action == AuditAction.USER_INVITED
    assert event.object_type == "accounts.user"
    assert event.object_id == str(target.pk)
    assert event.object_repr == "owner@example.com"
    assert event.changes == {"roles": ["OWNER"]}
    assert event.ip == "10.0.0.5"
    assert event.user_agent == "Mozilla/5.0"


def test_record_without_actor_or_object():
    event = record(AuditAction.PASSWORD_RESET_REQUESTED, object_repr="reset request")
    assert event.actor is None and event.object_type == "" and event.object_repr == "reset request"


def test_actor_email_kept_when_user_deleted(actor):
    event = record(AuditAction.LOGIN, actor=actor)
    actor.delete()
    event.refresh_from_db()
    assert event.actor is None
    assert event.actor_email == "admin@example.com"


def test_audit_events_cannot_be_updated_or_deleted(actor):
    event = record(AuditAction.LOGIN, actor=actor)
    event.action = AuditAction.LOGOUT
    with pytest.raises(AuditEventImmutableError):
        event.save()
    with pytest.raises(AuditEventImmutableError):
        event.delete()
    with pytest.raises(AuditEventImmutableError):
        AuditEvent.objects.filter(pk=event.pk).update(action=AuditAction.LOGOUT)
    with pytest.raises(AuditEventImmutableError):
        AuditEvent.objects.all().delete()
    assert AuditEvent.objects.get(pk=event.pk).action == AuditAction.LOGIN


def test_client_ip_prefers_forwarded_for():
    request = RequestFactory().get(
        "/", HTTP_X_FORWARDED_FOR="203.0.113.7, 10.0.0.1", REMOTE_ADDR="10.0.0.1"
    )
    assert client_ip(request) == "203.0.113.7"
    assert client_ip(RequestFactory().get("/", REMOTE_ADDR="10.0.0.9")) == "10.0.0.9"
    assert client_ip(None) is None


def test_invalid_forwarded_ip_is_ignored():
    request = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="not-an-ip", REMOTE_ADDR="10.0.0.2")
    assert client_ip(request) == "10.0.0.2"


def test_changes_must_be_json_serializable(actor):
    with pytest.raises(TypeError):
        record(AuditAction.LOGIN, actor=actor, changes={"bad": object()})


def test_long_user_agent_is_truncated(actor):
    request = RequestFactory().get("/", HTTP_USER_AGENT="x" * 400)
    assert len(record(AuditAction.LOGIN, actor=actor, request=request).user_agent) == 255


def test_admin_is_read_only(actor):
    model_admin = admin.site._registry[AuditEvent]
    request = RequestFactory().get("/")
    request.user = actor
    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request)
    assert not model_admin.has_delete_permission(request)


def test_str_is_readable(actor):
    assert "admin@example.com" in str(record(AuditAction.LOGIN, actor=actor))
