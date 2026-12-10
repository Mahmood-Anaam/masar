"""Bilingual configuration labels (I18N-03).

Configuration items keep an Arabic and an English value (``name_ar``/``name_en``). The page
shows the value in the current language and falls back to the other one when it is empty.
"""

from django.utils.translation import get_language


def bilingual(obj, field: str) -> str:
    """Return ``obj.<field>_<lang>`` for the current language, else the other language."""
    current = (get_language() or "ar")[:2]
    other = "en" if current == "ar" else "ar"
    return getattr(obj, f"{field}_{current}", "") or getattr(obj, f"{field}_{other}", "") or ""
