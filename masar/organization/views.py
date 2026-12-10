"""Organization settings (ADMIN) and the logo endpoint. Thin views over ``services``."""

import hashlib

from django.contrib import messages
from django.db.models import Count
from django.http import Http404, HttpResponse, HttpResponseNotModified
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from masar.core.permissions import Action, require

from . import services
from .forms import ProfileForm, UnitForm
from .models import OrganizationProfile, OrgUnit

ERROR_MESSAGES = {
    "time_zone": lambda: _("Choose a valid time zone."),
    "logo_type": lambda: _("The logo must be a PNG, JPEG or WebP image."),
    "logo_size": lambda: _("The logo must not exceed 512 KB."),
    "duplicate_code": lambda: _("Another unit already uses this code."),
    "cycle": lambda: _("A unit cannot be placed under itself or one of its sub-units."),
    "in_use": lambda: _(
        "This unit has sub-units or users. Move them first, or deactivate the unit instead."
    ),
}


@require(Action.MANAGE_ORGANIZATION)
def profile(request):
    current = OrganizationProfile.get()
    initial = {
        "name_ar": current.name_ar,
        "name_en": current.name_en,
        "default_language": current.default_language,
        "time_zone": current.time_zone,
    }
    form = ProfileForm(request.POST or None, request.FILES or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            services.update_profile(
                request.user,
                data,
                logo_file=data.get("logo") or None,
                remove_logo=data.get("remove_logo", False),
                request=request,
            )
        except services.OrganizationError as error:
            form.add_error(None, ERROR_MESSAGES[error.code]())
        else:
            messages.success(request, _("Organization profile saved."))
            return redirect("organization:profile")
    return render(request, "organization/profile.html", {"form": form, "profile": current})


def logo(request):
    """The organization logo (behind the login wall like every page)."""
    current = OrganizationProfile.get()
    if not current.logo:
        raise Http404
    content = bytes(current.logo)
    etag = '"' + hashlib.sha256(content).hexdigest()[:32] + '"'
    if request.headers.get("If-None-Match") == etag:
        return HttpResponseNotModified()
    response = HttpResponse(content, content_type=current.logo_content_type)
    response["ETag"] = etag
    response["Cache-Control"] = "private, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response


def _tree(units):
    """Depth-first list of (unit, depth) so the page can indent the hierarchy."""
    children: dict[int | None, list[OrgUnit]] = {}
    for unit in units:
        children.setdefault(unit.parent_id, []).append(unit)
    ordered, stack = [], [(unit, 0) for unit in reversed(children.get(None, []))]
    while stack:
        unit, depth = stack.pop()
        ordered.append((unit, depth))
        stack.extend((child, depth + 1) for child in reversed(children.get(unit.pk, [])))
    return ordered


@require(Action.MANAGE_ORGANIZATION)
def unit_list(request):
    units = (
        OrgUnit.objects.select_related("parent")
        .annotate(member_count=Count("members"))
        .order_by("code")
    )
    rows = _tree(list(units))
    return render(request, "organization/unit_list.html", {"rows": rows})


def _unit_form_view(request, unit: OrgUnit | None):
    initial = {}
    if unit is not None:
        initial = {"code": unit.code, "name_ar": unit.name_ar, "name_en": unit.name_en,
                   "parent": unit.parent, "is_active": unit.is_active}  # fmt: skip
    form = UnitForm(request.POST or None, initial=initial, unit=unit)
    if request.method == "POST" and form.is_valid():
        try:
            if unit is None:
                services.create_unit(request.user, form.cleaned_data, request=request)
            else:
                services.update_unit(request.user, unit, form.cleaned_data, request=request)
        except services.OrganizationError as error:
            form.add_error(None, ERROR_MESSAGES[error.code]())
        else:
            messages.success(request, _("Unit saved."))
            return redirect("organization:unit_list")
    return render(request, "organization/unit_form.html", {"form": form, "unit": unit})


@require(Action.MANAGE_ORGANIZATION)
def unit_create(request):
    return _unit_form_view(request, None)


@require(Action.MANAGE_ORGANIZATION)
def unit_edit(request, pk: int):
    return _unit_form_view(request, get_object_or_404(OrgUnit, pk=pk))


@require(Action.MANAGE_ORGANIZATION)
@require_POST
def unit_delete(request, pk: int):
    unit = get_object_or_404(OrgUnit, pk=pk)
    try:
        services.delete_unit(request.user, unit, request=request)
    except services.OrganizationError as error:
        messages.error(request, ERROR_MESSAGES[error.code]())
    else:
        messages.success(request, _("Unit deleted."))
    return redirect("organization:unit_list")
