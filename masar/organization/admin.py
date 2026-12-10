from django.contrib import admin

from .models import OrganizationProfile, OrgUnit


@admin.register(OrganizationProfile)
class OrganizationProfileAdmin(admin.ModelAdmin):
    list_display = ("name_ar", "name_en", "default_language", "time_zone")


@admin.register(OrgUnit)
class OrgUnitAdmin(admin.ModelAdmin):
    list_display = ("code", "name_ar", "name_en", "parent", "is_active")
    list_filter = ("is_active",)
    search_fields = ("code", "name_ar", "name_en")
