"""Template context shared by every page."""

from django.conf import settings
from django.utils.translation import get_language, get_language_bidi


def ui(request) -> dict:
    current = get_language() or settings.LANGUAGE_CODE
    other_code, other_name = next(
        ((code, name) for code, name in settings.LANGUAGES if code != current),
        settings.LANGUAGES[0],
    )
    return {
        "text_direction": "rtl" if get_language_bidi() else "ltr",
        "other_language": {"code": other_code, "name": other_name},
        "brand_name": settings.MASAR_BRAND_NAME,
        "masar_version": settings.MASAR_VERSION,
    }
