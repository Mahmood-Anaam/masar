"""Invite the first administrators of a new Masar installation.

``MASAR_BOOTSTRAP_ADMIN_EMAIL`` holds one e-mail or a comma-separated list. The command is
idempotent and safe to run on every start (``python -m masar.serve`` runs it before the web
server): it does nothing when an active administrator exists or the variable is empty, each
address is handled independently, and it never stops the web server from starting.
"""

import os

from django.conf import settings
from django.core.management.base import BaseCommand

from masar.accounts import services
from masar.accounts.auth_provider import AuthError, UserAlreadyRegistered, get_auth_provider
from masar.accounts.models import User, UserRole
from masar.audit.models import AuditAction
from masar.audit.services import record
from masar.core.permissions import Role


def bootstrap_emails() -> list[str]:
    raw = os.environ.get("MASAR_BOOTSTRAP_ADMIN_EMAIL", "")
    emails: list[str] = []
    for part in raw.split(","):
        email = part.strip().lower()
        if email and email not in emails:
            emails.append(email)
    return emails


class Command(BaseCommand):
    help = "Invite the first administrators from MASAR_BOOTSTRAP_ADMIN_EMAIL (idempotent)."

    def handle(self, *args, **options):
        emails = bootstrap_emails()
        name = os.environ.get("MASAR_BOOTSTRAP_ADMIN_NAME", "").strip()
        if not emails:
            self.stdout.write("bootstrap_admin: skipped (MASAR_BOOTSTRAP_ADMIN_EMAIL not set).")
            return
        if not settings.MASAR_SITE_URL:
            self.stdout.write("bootstrap_admin: skipped (MASAR_SITE_URL is required for links).")
            return
        if User.objects.filter(is_active=True, role_assignments__role=Role.ADMIN).exists():
            self.stdout.write("bootstrap_admin: skipped (an active administrator exists).")
            return
        for email in emails:
            self._invite(email, name if len(emails) == 1 else "")

    def _invite(self, email: str, name: str) -> None:
        if User.objects.filter(email__iexact=email).exists():
            self.stdout.write(
                f"bootstrap_admin: skipped {email} (already exists; grant the role manually)."
            )
            return
        try:
            uid = get_auth_provider().invite(email, services.confirm_url(), {"full_name": name})
        except UserAlreadyRegistered:
            self.stdout.write(f"bootstrap_admin: {email} is already registered in Supabase Auth.")
            return
        except AuthError:
            self.stdout.write(
                f"bootstrap_admin: identity service unavailable for {email}; will retry next start."
            )
            return
        user = User.objects.create_user(email=email, full_name=name, supabase_uid=uid)
        UserRole.objects.create(user=user, role=Role.ADMIN)
        record(AuditAction.USER_INVITED, obj=user, changes={"roles": ["ADMIN"], "bootstrap": True})
        self.stdout.write(self.style.SUCCESS(f"bootstrap_admin: invitation sent to {email}."))
