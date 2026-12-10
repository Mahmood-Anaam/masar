"""Append-only audit log (AUD-01..03). Rows can be created, never changed or deleted."""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class AuditEventImmutableError(Exception):
    """Raised on any attempt to change or delete an audit record."""


class AuditAction(models.TextChoices):
    LOGIN = "LOGIN", _("Signed in")
    LOGIN_FAILED = "LOGIN_FAILED", _("Failed sign-in")
    LOGOUT = "LOGOUT", _("Signed out")
    PASSWORD_RESET_REQUESTED = "PASSWORD_RESET_REQUESTED", _("Password reset requested")
    PASSWORD_SET = "PASSWORD_SET", _("Password set")
    PASSWORD_CHANGED = "PASSWORD_CHANGED", _("Password changed")
    USER_INVITED = "USER_INVITED", _("User invited")
    USER_UPDATED = "USER_UPDATED", _("User updated")
    USER_DEACTIVATED = "USER_DEACTIVATED", _("User deactivated")
    USER_REACTIVATED = "USER_REACTIVATED", _("User reactivated")
    ORG_PROFILE_UPDATED = "ORG_PROFILE_UPDATED", _("Organization profile updated")
    ORG_UNIT_CREATED = "ORG_UNIT_CREATED", _("Organizational unit created")
    ORG_UNIT_UPDATED = "ORG_UNIT_UPDATED", _("Organizational unit updated")
    ORG_UNIT_DELETED = "ORG_UNIT_DELETED", _("Organizational unit deleted")


class AuditEventQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise AuditEventImmutableError("Audit events cannot be updated.")

    def delete(self):
        raise AuditEventImmutableError("Audit events cannot be deleted.")


class AuditEvent(models.Model):
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name=_("actor"),
    )
    actor_email = models.EmailField(_("actor e-mail"), blank=True)
    action = models.CharField(_("action"), max_length=40, choices=AuditAction.choices)
    object_type = models.CharField(_("object type"), max_length=100, blank=True)
    object_id = models.CharField(_("object ID"), max_length=64, blank=True)
    object_repr = models.CharField(_("object"), max_length=255, blank=True)
    changes = models.JSONField(_("changes"), default=dict, blank=True)
    ip = models.GenericIPAddressField(_("IP address"), null=True, blank=True)
    user_agent = models.CharField(_("user agent"), max_length=255, blank=True)
    created_at = models.DateTimeField(_("time"), auto_now_add=True, db_index=True)

    objects = AuditEventQuerySet.as_manager()

    class Meta:
        verbose_name = _("audit event")
        verbose_name_plural = _("audit events")
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["object_type", "object_id"])]

    def __str__(self) -> str:
        return f"{self.created_at:%Y-%m-%d %H:%M} {self.actor_email or '-'} {self.action}"

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise AuditEventImmutableError("Audit events cannot be updated.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditEventImmutableError("Audit events cannot be deleted.")
