"""Authentication views. All of them are thin: forms + services."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render
from django.urls import reverse, translate_url
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from . import services
from .forms import ChangePasswordForm, ForgotPasswordForm, LoginForm, NewPasswordForm

SIGN_IN_MESSAGES = {
    "invalid": lambda: _("The e-mail or password is incorrect."),
    "locked": lambda: _(
        "Sign-in is temporarily blocked after too many failed attempts. Try again in 15 minutes."
    ),
    "unavailable": lambda: _(
        "The sign-in service is temporarily unavailable. Please try again shortly."
    ),
}


def _safe_next(request, candidate: str | None) -> str:
    if candidate and url_has_allowed_host_and_scheme(
        candidate, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return candidate
    return reverse(settings.LOGIN_REDIRECT_URL)


@login_not_required
@never_cache
@csrf_protect
def login_view(request):
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)
    next_url = request.POST.get("next") or request.GET.get("next", "")
    form = LoginForm(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        try:
            user = services.sign_in(
                request, form.cleaned_data["email"], form.cleaned_data["password"]
            )
        except services.SignInError as exc:
            error = SIGN_IN_MESSAGES[exc.code]()
        else:
            language = user.preferred_language
            target = translate_url(_safe_next(request, next_url), language)
            response = redirect(target)
            response.set_cookie(
                settings.LANGUAGE_COOKIE_NAME,
                language,
                samesite="Lax",
                secure=request.is_secure(),
                httponly=False,
            )
            return response
    return render(request, "accounts/login.html", {"form": form, "error": error, "next": next_url})


@require_POST
def logout_view(request):
    services.sign_out(request)
    return redirect("accounts:login")


PASSWORD_FLOW_MESSAGES = {
    "unavailable": lambda: _(
        "The sign-in service is temporarily unavailable. Please try again shortly."
    ),
    "weak": lambda: _("The password does not meet the security policy. Choose a stronger one."),
    "wrong_current": lambda: _("The current password is incorrect."),
}


@login_not_required
@never_cache
@csrf_protect
def forgot_password_view(request):
    form = ForgotPasswordForm(request.POST or None)
    sent = False
    error = None
    if request.method == "POST" and form.is_valid():
        try:
            services.request_password_reset(request, form.cleaned_data["email"])
            sent = True
        except services.PasswordFlowError as exc:
            error = PASSWORD_FLOW_MESSAGES[exc.code]()
    return render(
        request, "accounts/forgot_password.html", {"form": form, "sent": sent, "error": error}
    )


@login_not_required
@never_cache
def confirm_view(request):
    """Target of the links in Supabase e-mails (not language-prefixed)."""
    try:
        user = services.confirm_email_token(
            request, request.GET.get("token_hash", ""), request.GET.get("type", "")
        )
    except services.PasswordFlowError as exc:
        return render(
            request,
            "accounts/confirm_error.html",
            {"unavailable": exc.code == "unavailable"},
            status=503 if exc.code == "unavailable" else 400,
        )
    with translation.override(user.preferred_language):
        return redirect(reverse("accounts:set_password"))


@login_not_required
@never_cache
@csrf_protect
def set_password_view(request):
    user = services.pending_password_user(request)
    if user is None:
        return redirect("accounts:forgot_password")
    form = NewPasswordForm(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        try:
            services.set_password(request, form.cleaned_data["password1"])
        except services.PasswordFlowError as exc:
            if exc.code == "expired":
                return redirect("accounts:forgot_password")
            error = PASSWORD_FLOW_MESSAGES[exc.code]()
        else:
            return redirect(settings.LOGIN_REDIRECT_URL)
    return render(
        request, "accounts/set_password.html", {"form": form, "error": error, "pending_user": user}
    )


@never_cache
@csrf_protect
def change_password_view(request):
    form = ChangePasswordForm(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        try:
            services.change_password(
                request, form.cleaned_data["current_password"], form.cleaned_data["password1"]
            )
        except services.PasswordFlowError as exc:
            if exc.code == "wrong_current":
                form.add_error("current_password", PASSWORD_FLOW_MESSAGES[exc.code]())
            else:
                error = PASSWORD_FLOW_MESSAGES[exc.code]()
        else:
            messages.success(request, _("Your password has been changed."))
            return redirect(settings.LOGIN_REDIRECT_URL)
    return render(request, "accounts/change_password.html", {"form": form, "error": error})
