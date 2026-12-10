from zoneinfo import available_timezones

from django import forms
from django.conf import settings
from django.utils.translation import gettext_lazy as _

from .models import OrgUnit

_INPUT = {"class": "field-input"}


def _time_zone_choices():
    return [(name, name) for name in sorted(available_timezones())]


class ProfileForm(forms.Form):
    name_ar = forms.CharField(
        label=_("Organization name (Arabic)"),
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={**_INPUT, "dir": "rtl", "lang": "ar"}),
    )
    name_en = forms.CharField(
        label=_("Organization name (English)"),
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={**_INPUT, "dir": "ltr", "lang": "en"}),
    )
    default_language = forms.ChoiceField(
        label=_("Default language"),
        choices=settings.LANGUAGES,
        widget=forms.Select(attrs=_INPUT),
    )
    time_zone = forms.ChoiceField(
        label=_("Time zone"), choices=_time_zone_choices, widget=forms.Select(attrs=_INPUT)
    )
    logo = forms.FileField(
        label=_("Logo"),
        required=False,
        help_text=_("PNG, JPEG or WebP, up to 512 KB."),
        widget=forms.ClearableFileInput(
            attrs={**_INPUT, "accept": "image/png,image/jpeg,image/webp"}
        ),
    )
    remove_logo = forms.BooleanField(label=_("Remove the current logo"), required=False)

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("name_ar", "").strip() or cleaned.get("name_en", "").strip()):
            raise forms.ValidationError(_("Enter the organization name in at least one language."))
        return cleaned


class UnitForm(forms.Form):
    code = forms.CharField(
        label=_("Code"),
        max_length=30,
        widget=forms.TextInput(attrs={**_INPUT, "dir": "ltr"}),
        help_text=_("A short unique reference, e.g. FIN."),
    )
    name_ar = forms.CharField(
        label=_("Name (Arabic)"),
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={**_INPUT, "dir": "rtl", "lang": "ar"}),
    )
    name_en = forms.CharField(
        label=_("Name (English)"),
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={**_INPUT, "dir": "ltr", "lang": "en"}),
    )
    parent = forms.ModelChoiceField(
        label=_("Parent unit"),
        queryset=OrgUnit.objects.none(),
        required=False,
        empty_label=_("— None (top level) —"),
        widget=forms.Select(attrs=_INPUT),
    )
    is_active = forms.BooleanField(label=_("Active"), required=False, initial=True)

    def __init__(self, *args, unit: OrgUnit | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        parents = OrgUnit.objects.select_related("parent")
        if unit is not None:
            parents = parents.exclude(pk=unit.pk)
        self.fields["parent"].queryset = parents

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get("name_ar", "").strip() or cleaned.get("name_en", "").strip()):
            raise forms.ValidationError(_("Enter the name in at least one language."))
        return cleaned
