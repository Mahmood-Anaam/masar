"""Base layout, design system and local-only assets (design §9.1, Review Focus 5)."""

import re
from pathlib import Path

import pytest
from django.conf import settings
from django.template.loader import render_to_string

TEMPLATES_DIR = Path(settings.BASE_DIR) / "templates"
STATIC_DIR = Path(settings.BASE_DIR) / "static"
PHYSICAL_SPACING = re.compile(
    r"\b-?(ml|mr|pl|pr|left|right|rounded-l|rounded-r|border-l|border-r)-"
)
PHYSICAL_TEXT_ALIGN = re.compile(r"\btext-(left|right)\b")


@pytest.mark.django_db
def test_base_loads_only_local_assets(logged_in_client):
    html = logged_in_client.get("/ar/").content.decode()
    assert "/static/css/app.css" in html
    assert "/static/vendor/htmx.min.js" in html
    assert "/static/vendor/alpine-csp.min.js" in html
    assert "cdn" not in html.lower()
    assert "googleapis" not in html


def test_compiled_assets_exist():
    for relative in [
        "css/app.css",
        "vendor/htmx.min.js",
        "vendor/alpine-csp.min.js",
        "vendor/chart.umd.min.js",
        "img/logo-masar.svg",
    ]:
        assert (STATIC_DIR / relative).is_file(), relative
    assert list((STATIC_DIR / "fonts" / "cairo").glob("*.woff2"))
    assert list((STATIC_DIR / "fonts" / "inter").glob("*.woff2"))


def test_compiled_css_contains_design_tokens():
    css = (STATIC_DIR / "css" / "app.css").read_text()
    assert "Cairo" in css and "Inter" in css
    lowered = css.lower()
    assert "#0e5e6f" in lowered or "14 94 111" in lowered  # primary-700 (hex or rgb form)


def test_templates_use_logical_direction_utilities_only():
    offending = []
    for template in TEMPLATES_DIR.rglob("*.html"):
        for number, line in enumerate(template.read_text().splitlines(), start=1):
            if PHYSICAL_SPACING.search(line) or PHYSICAL_TEXT_ALIGN.search(line):
                offending.append(f"{template.relative_to(TEMPLATES_DIR)}:{number}")
    assert offending == []


def test_user_text_component_sets_dir_auto():
    out = render_to_string("components/user_text.html", {"text": "Payment بوابة الدفع"})
    assert 'dir="auto"' in out
    assert "Payment بوابة الدفع" in out


def test_user_text_component_escapes_html():
    out = render_to_string("components/user_text.html", {"text": "<script>x</script>"})
    assert "<script>" not in out


def test_badge_component_always_renders_text_label():
    out = render_to_string("components/badge.html", {"label": "حرجة", "tone": "danger"})
    assert "حرجة" in out


@pytest.mark.django_db
def test_app_shell_has_navigation_and_skip_link(logged_in_client):
    html = logged_in_client.get("/ar/").content.decode()
    assert 'href="#main"' in html
    assert "<nav" in html
    assert 'id="main"' in html


@pytest.mark.django_db
def test_styleguide_available_in_debug(logged_in_client, settings):
    settings.DEBUG = True
    assert logged_in_client.get("/ar/styleguide/").status_code == 200


@pytest.mark.django_db
def test_styleguide_hidden_in_production(logged_in_client, settings):
    settings.DEBUG = False
    assert logged_in_client.get("/ar/styleguide/").status_code == 404


@pytest.mark.django_db
def test_404_page_is_branded_and_localized(logged_in_client, settings):
    settings.DEBUG = False
    response = logged_in_client.get("/en/does-not-exist/")
    assert response.status_code == 404
    html = response.content.decode()
    assert "Masar" in html and 'dir="ltr"' in html


@pytest.mark.django_db
def test_404_page_in_arabic(logged_in_client, settings):
    settings.DEBUG = False
    html = logged_in_client.get("/ar/does-not-exist/").content.decode()
    assert "مسار" in html and 'dir="rtl"' in html


def test_kpi_value_is_isolated_from_page_direction():
    """'9 / 12' must not be reordered to '12 / 9' inside an RTL page."""
    out = render_to_string("components/kpi_card.html", {"label": "x", "value": "9 / 12"})
    assert '<bdi dir="ltr"' in out


def test_classes_used_by_javascript_are_compiled():
    """Classes toggled from static/js/app.js must exist in app.css (mobile menu)."""
    css = (STATIC_DIR / "css" / "app.css").read_text()
    assert r".\!translate-x-0" in css
