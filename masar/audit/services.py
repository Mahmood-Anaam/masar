"""Writing audit records. Call ``record`` inside the same transaction as the change."""

from __future__ import annotations

import ipaddress
import json

from .models import AuditAction, AuditEvent


def client_ip(request) -> str | None:
    """Client address: first X-Forwarded-For entry (set by the Wasmer edge), else REMOTE_ADDR."""
    if request is None:
        return None
    candidates = []
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        candidates.append(forwarded.split(",")[0].strip())
    candidates.append(request.META.get("REMOTE_ADDR", ""))
    for candidate in candidates:
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            continue
    return None


def record(
    action: AuditAction,
    *,
    actor=None,
    obj=None,
    changes: dict | None = None,
    request=None,
    object_repr: str = "",
) -> AuditEvent:
    changes = changes or {}
    json.dumps(changes)  # fail fast (TypeError) on non-serializable values
    event = AuditEvent(
        actor=actor if getattr(actor, "pk", None) else None,
        actor_email=getattr(actor, "email", "") or "",
        action=action,
        object_type=obj._meta.label_lower if obj is not None else "",
        object_id=str(obj.pk) if obj is not None else "",
        object_repr=(object_repr or (str(obj) if obj is not None else ""))[:255],
        changes=changes,
        ip=client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "") if request else "")[:255],
    )
    event.save()
    return event
