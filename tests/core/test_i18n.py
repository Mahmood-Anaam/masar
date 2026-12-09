"""Arabic/English URLs, direction and language switching (I18N-01, Review Focus 1)."""

import pytest

pytestmark = pytest.mark.django_db


def test_root_redirects_to_arabic_by_default(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.url == "/ar/"


def test_root_respects_accept_language_english(client):
    assert client.get("/", HTTP_ACCEPT_LANGUAGE="en-US,en;q=0.9").url == "/en/"


def test_unsupported_language_falls_back_to_arabic(client):
    assert client.get("/", HTTP_ACCEPT_LANGUAGE="fr").url == "/ar/"


def test_arabic_page_is_rtl_and_translated(client):
    html = client.get("/ar/").content.decode()
    assert '<html lang="ar" dir="rtl"' in html
    assert "مسار" in html


def test_english_page_is_ltr(client):
    html = client.get("/en/").content.decode()
    assert '<html lang="en" dir="ltr"' in html
    assert "Masar" in html


def test_language_switch_redirects_to_same_page_in_other_language(client):
    response = client.post("/i18n/setlang/", {"language": "en", "next": "/ar/"})
    assert response.status_code == 302
    assert response.url == "/en/"


def test_page_offers_switch_to_other_language(client):
    html = client.get("/ar/").content.decode()
    assert 'value="en"' in html and "English" in html
