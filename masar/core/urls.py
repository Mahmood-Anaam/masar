from django.urls import path

from . import views

# Not language-prefixed (machine endpoints).
urlpatterns = [path("health/", views.health, name="health")]

# Language-prefixed pages (/ar/…, /en/…), included through i18n_patterns.
i18n_urlpatterns = [
    path("", views.home, name="home"),
    path("styleguide/", views.styleguide, name="styleguide"),
]
