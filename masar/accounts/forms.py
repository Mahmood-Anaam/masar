from django import forms
from django.utils.translation import gettext_lazy as _


class LoginForm(forms.Form):
    email = forms.EmailField(
        label=_("E-mail"),
        widget=forms.EmailInput(
            attrs={
                "autocomplete": "username",
                "dir": "ltr",
                "autofocus": True,
                "class": "field-input",
            }
        ),
    )
    password = forms.CharField(
        label=_("Password"),
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "dir": "ltr", "class": "field-input"}
        ),
    )


MIN_PASSWORD_LENGTH = 12


def _password_widget(autocomplete: str) -> forms.PasswordInput:
    return forms.PasswordInput(
        attrs={"autocomplete": autocomplete, "dir": "ltr", "class": "field-input"}
    )


class ForgotPasswordForm(forms.Form):
    email = forms.EmailField(
        label=_("E-mail"),
        widget=forms.EmailInput(
            attrs={"autocomplete": "username", "dir": "ltr", "class": "field-input"}
        ),
    )


class NewPasswordForm(forms.Form):
    """Masar's password policy (mirrors the Supabase policy, see deployment guide)."""

    password1 = forms.CharField(
        label=_("New password"),
        strip=False,
        widget=_password_widget("new-password"),
        help_text=_("At least 12 characters, including at least one letter and one digit."),
    )
    password2 = forms.CharField(
        label=_("Confirm new password"), strip=False, widget=_password_widget("new-password")
    )

    def clean_password1(self):
        password = self.cleaned_data["password1"]
        errors = []
        if len(password) < MIN_PASSWORD_LENGTH:
            errors.append(_("The password must be at least 12 characters long."))
        if not any(ch.isalpha() for ch in password):
            errors.append(_("The password must contain at least one letter."))
        if not any(ch.isdigit() for ch in password):
            errors.append(_("The password must contain at least one digit."))
        if errors:
            raise forms.ValidationError(errors)
        return password

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password1") and cleaned.get("password1") != cleaned.get("password2"):
            self.add_error("password2", _("The two passwords do not match."))
        return cleaned


class ChangePasswordForm(NewPasswordForm):
    current_password = forms.CharField(
        label=_("Current password"), strip=False, widget=_password_widget("current-password")
    )
    field_order = ["current_password", "password1", "password2"]
