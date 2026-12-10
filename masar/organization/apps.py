from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class OrganizationConfig(AppConfig):
    name = "masar.organization"
    label = "organization"
    verbose_name = _("Organization")
