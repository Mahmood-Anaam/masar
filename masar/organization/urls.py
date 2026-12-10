from django.urls import path

from . import views

app_name = "organization"

urlpatterns = [
    path("settings/organization/", views.profile, name="profile"),
    path("settings/units/", views.unit_list, name="unit_list"),
    path("settings/units/new/", views.unit_create, name="unit_create"),
    path("settings/units/<int:pk>/edit/", views.unit_edit, name="unit_edit"),
    path("settings/units/<int:pk>/delete/", views.unit_delete, name="unit_delete"),
]
