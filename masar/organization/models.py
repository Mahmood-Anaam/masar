"""Organization profile (singleton) and organizational units (ORG-01..03).

Nothing here is pre-filled: a fresh installation starts with an empty profile and no units.
"""

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from masar.core.labels import bilingual


class OrganizationProfile(models.Model):
    """The single organization served by this deployment (one deployment per organization)."""

    name_ar = models.CharField(_("name (Arabic)"), max_length=200, blank=True)
    name_en = models.CharField(_("name (English)"), max_length=200, blank=True)
    # Stored in the database: Wasmer's file system does not keep uploads (plan call 1).
    logo = models.BinaryField(_("logo"), null=True, blank=True, editable=False)
    logo_content_type = models.CharField(max_length=50, blank=True, editable=False)
    logo_updated_at = models.DateTimeField(null=True, blank=True, editable=False)
    default_language = models.CharField(
        _("default language"), max_length=2, choices=settings.LANGUAGES, default="ar"
    )
    time_zone = models.CharField(_("time zone"), max_length=64, default=settings.TIME_ZONE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = _("organization profile")
        verbose_name_plural = _("organization profile")

    def __str__(self) -> str:
        return bilingual(self, "name") or str(_("Organization"))

    @classmethod
    def get(cls) -> "OrganizationProfile":
        """Return the single profile row, creating an empty one on first use."""
        profile = cls.objects.order_by("pk").first()
        return profile or cls.objects.create()

    @property
    def display_name(self) -> str:
        return bilingual(self, "name")

    @property
    def has_logo(self) -> bool:
        # Uses the content type, so the (deferred) logo bytes are not loaded.
        return bool(self.logo_content_type)


class OrgUnit(models.Model):
    """An organizational unit; units form a hierarchy through ``parent``."""

    code = models.CharField(_("code"), max_length=30, unique=True)
    name_ar = models.CharField(_("name (Arabic)"), max_length=200, blank=True)
    name_en = models.CharField(_("name (English)"), max_length=200, blank=True)
    parent = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("parent unit"),
    )
    is_active = models.BooleanField(_("active"), default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = _("organizational unit")
        verbose_name_plural = _("organizational units")
        ordering = ["code"]

    def __str__(self) -> str:
        return bilingual(self, "name") or self.code

    def ancestors(self) -> list["OrgUnit"]:
        """Parents from nearest to root. Stops on a cycle (which services prevent anyway)."""
        chain, seen, node = [], {self.pk}, self.parent
        while node is not None and node.pk not in seen:
            chain.append(node)
            seen.add(node.pk)
            node = node.parent
        return chain

    @property
    def depth(self) -> int:
        return len(self.ancestors())


# --- Per-process cache of the profile (read on every request by the middleware) ----------

_PROFILE_CACHE_KEY = "masar:organization-profile"
_PROFILE_CACHE_SECONDS = 60


def cached_profile() -> OrganizationProfile:
    """The profile without the logo bytes, cached briefly; cleared whenever it is saved."""
    from django.core.cache import cache
    from django.db import DatabaseError

    profile = cache.get(_PROFILE_CACHE_KEY)
    if profile is None:
        try:
            OrganizationProfile.get()
            profile = OrganizationProfile.objects.defer("logo").order_by("pk").first()
        except DatabaseError:
            # Database unreachable: serve defaults so error pages and /health/ still render.
            return OrganizationProfile()
        cache.set(_PROFILE_CACHE_KEY, profile, _PROFILE_CACHE_SECONDS)
    return profile


def clear_profile_cache(**kwargs) -> None:
    from django.core.cache import cache

    cache.delete(_PROFILE_CACHE_KEY)


models.signals.post_save.connect(clear_profile_cache, sender=OrganizationProfile)
