"""Template helpers shared by every app."""

from django import template

from masar.core.labels import bilingual

register = template.Library()

# Literal class names so Tailwind (which scans masar/**/*.py) keeps them in the CSS build.
_INDENT_CLASSES = ("ps-0", "ps-6", "ps-12", "ps-16", "ps-20", "ps-24")


@register.simple_tag
def label(obj, field: str = "name") -> str:
    """``{% label unit "name" %}``: bilingual value in the current language (I18N-03)."""
    return bilingual(obj, field)


@register.filter
def indent_class(depth: int) -> str:
    """Logical start padding for a hierarchy level (RTL-safe), capped at 5 levels."""
    return _INDENT_CLASSES[min(max(int(depth), 0), len(_INDENT_CLASSES) - 1)]
