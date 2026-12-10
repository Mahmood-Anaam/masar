"""Apply the organization's time zone and default language to every request (ORG-01)."""

import zoneinfo

from django.conf import settings
from django.utils import timezone

from .models import cached_profile


class OrganizationMiddleware:
    """Place before ``LocaleMiddleware``.

    - Activates the profile's time zone for date display.
    - Without an explicit language choice (cookie), the organization's default language wins
      over the browser's ``Accept-Language`` when picking ``/ar/`` or ``/en/``.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        profile = cached_profile()
        try:
            timezone.activate(zoneinfo.ZoneInfo(profile.time_zone))
        except (zoneinfo.ZoneInfoNotFoundError, ValueError):
            timezone.deactivate()
        if settings.LANGUAGE_COOKIE_NAME not in request.COOKIES:
            request.META["HTTP_ACCEPT_LANGUAGE"] = profile.default_language
        try:
            return self.get_response(request)
        finally:
            timezone.deactivate()
