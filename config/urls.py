"""Root URL configuration.

Machine endpoints (health) are not language-prefixed; every page is served under
``/ar/`` or ``/en/`` (I18N-01).
"""

from django.conf.urls.i18n import i18n_patterns
from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.urls import include, path
from django.views.i18n import set_language

from masar.accounts.views import confirm_view
from masar.core.urls import i18n_urlpatterns as core_pages
from masar.organization.views import logo as organization_logo

urlpatterns = [
    path("", include("masar.core.urls")),
    # Target of Supabase e-mail links: {{ .SiteURL }}/auth/confirm?token_hash=…&type=…
    path("auth/confirm", confirm_view, name="auth_confirm"),
    path("org/logo", organization_logo, name="organization_logo"),
    path("i18n/setlang/", login_not_required(set_language), name="set_language"),
    path("django-admin/", admin.site.urls),
]

urlpatterns += i18n_patterns(
    path("", include((core_pages, "core"))),
    path("", include("masar.accounts.urls")),
    path("", include("masar.organization.urls")),
    prefix_default_language=True,
)
