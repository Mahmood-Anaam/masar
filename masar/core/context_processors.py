"""Template context shared by every page."""

from django.conf import settings
from django.utils.translation import get_language, get_language_bidi

from masar.organization.models import cached_profile

from .permissions import Action, can


def ui(request) -> dict:
    current = get_language() or settings.LANGUAGE_CODE
    other_code, other_name = next(
        ((code, name) for code, name in settings.LANGUAGES if code != current),
        settings.LANGUAGES[0],
    )
    organization = cached_profile()
    return {
        "organization": organization,
        "text_direction": "rtl" if get_language_bidi() else "ltr",
        "other_language": {"code": other_code, "name": other_name},
        "brand_name": organization.display_name or settings.MASAR_BRAND_NAME,
        "masar_version": settings.MASAR_VERSION,
        # Template access to the permission policy, e.g. {% if can.manage_users %}
        "can": {action.value: can(request.user, action) for action in Action}
        if hasattr(request, "user")
        else {},
    }
