"""Administrator user management and self-service profile (thin views over services)."""

from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, translate_url
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from masar.core.permissions import Action, Role, require
from masar.organization.models import OrgUnit

from . import services
from .forms import InviteUserForm, ProfileForm, UserEditForm
from .models import User

MANAGEMENT_MESSAGES = {
    "duplicate": lambda: _("A user with this e-mail already exists."),
    "already_registered": lambda: _(
        "This e-mail is already registered in the identity service. Contact technical support."
    ),
    "unavailable": lambda: _(
        "The sign-in service is temporarily unavailable. Please try again shortly."
    ),
    "last_admin": lambda: _(
        "This is the last active administrator; assign another administrator first."
    ),
    "already_active": lambda: _(
        "This user has already activated the account. Ask them to use 'Forgot your password?'."
    ),
}


@require(Action.MANAGE_USERS)
def user_list(request):
    users = (
        User.objects.select_related("org_unit")
        .prefetch_related("role_assignments")
        .order_by("-is_active", "email")
    )
    query = request.GET.get("q", "").strip()
    role = request.GET.get("role", "")
    status = request.GET.get("status", "")
    unit = request.GET.get("unit", "")
    if unit.isdigit():
        users = users.filter(org_unit_id=int(unit))
    if query:
        users = users.filter(Q(email__icontains=query) | Q(full_name__icontains=query))
    if role in Role.values:
        users = users.filter(role_assignments__role=role)
    if status == "active":
        users = users.filter(is_active=True)
    elif status == "inactive":
        users = users.filter(is_active=False)
    return render(
        request,
        "accounts/users/list.html",
        {"users": users.distinct(), "query": query, "role": role, "status": status,
         "roles": Role.choices, "unit": unit, "units": OrgUnit.objects.order_by("code")},
    )  # fmt: skip


@require(Action.MANAGE_USERS)
def user_invite(request):
    form = InviteUserForm(request.POST or None, initial={"preferred_language": "ar"})
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            user = services.invite_user(
                request.user,
                email=data["email"],
                full_name=data["full_name"],
                roles=set(data["roles"]),
                language=data["preferred_language"],
                org_unit=data["org_unit"],
                request=request,
            )
        except services.UserManagementError as exc:
            form.add_error(None, MANAGEMENT_MESSAGES[exc.code]())
        else:
            messages.success(request, _("Invitation sent to %(email)s.") % {"email": user.email})
            return redirect("accounts:user_list")
    return render(request, "accounts/users/invite.html", {"form": form})


@require(Action.MANAGE_USERS)
def user_edit(request, pk: int):
    user = get_object_or_404(User, pk=pk)
    initial = {
        "full_name": user.full_name,
        "preferred_language": user.preferred_language,
        "roles": sorted(user.roles),
        "org_unit": user.org_unit,
    }
    form = UserEditForm(request.POST or None, initial=initial, current_unit=user.org_unit)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            services.update_user(
                request.user,
                user,
                full_name=data["full_name"],
                roles=set(data["roles"]),
                language=data["preferred_language"],
                org_unit=data["org_unit"],
                request=request,
            )
        except services.UserManagementError as exc:
            form.add_error(None, MANAGEMENT_MESSAGES[exc.code]())
        else:
            messages.success(request, _("User updated."))
            return redirect("accounts:user_list")
    return render(request, "accounts/users/edit.html", {"form": form, "target": user})


def _status_action(request, pk: int, operation, success_message: str):
    user = get_object_or_404(User, pk=pk)
    try:
        operation(request.user, user, request=request)
    except services.UserManagementError as exc:
        messages.error(request, MANAGEMENT_MESSAGES[exc.code]())
    else:
        messages.success(request, success_message)
    return redirect("accounts:user_list")


@require_POST
@require(Action.MANAGE_USERS)
def user_deactivate(request, pk: int):
    return _status_action(request, pk, services.deactivate_user, _("User deactivated."))


@require_POST
@require(Action.MANAGE_USERS)
def user_reactivate(request, pk: int):
    return _status_action(request, pk, services.reactivate_user, _("User reactivated."))


@require_POST
@require(Action.MANAGE_USERS)
def user_resend_invite(request, pk: int):
    return _status_action(request, pk, services.resend_invite, _("Invitation sent again."))


def profile(request):
    user = request.user
    form = ProfileForm(
        request.POST or None,
        initial={"full_name": user.full_name, "preferred_language": user.preferred_language},
    )
    if request.method == "POST" and form.is_valid():
        services.update_profile(
            user,
            full_name=form.cleaned_data["full_name"],
            language=form.cleaned_data["preferred_language"],
            request=request,
        )
        messages.success(request, _("Profile updated."))
        return redirect(translate_url(reverse("accounts:profile"), user.preferred_language))
    return render(request, "accounts/profile.html", {"form": form})
