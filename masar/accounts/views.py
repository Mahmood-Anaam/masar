"""Authentication views. All of them are thin: forms + services."""

from django.conf import settings
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render
from django.urls import reverse, translate_url
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from . import services
from .forms import LoginForm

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
