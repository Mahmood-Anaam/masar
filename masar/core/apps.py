from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _enable_rls(sender, using="default", **kwargs):
    from masar.core.rls import enable_rls_on_public_tables

    enable_rls_on_public_tables(using)


class CoreConfig(AppConfig):
    name = "masar.core"
    label = "core"
    verbose_name = "Masar core"

    def ready(self) -> None:
        # Runs after every `migrate`, so new tables are protected immediately.
        post_migrate.connect(_enable_rls, dispatch_uid="masar.core.enable_rls")
