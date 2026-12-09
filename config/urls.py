"""Root URL configuration."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("masar.core.urls")),
    path("django-admin/", admin.site.urls),
]
