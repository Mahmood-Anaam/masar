"""Custom user model (design §5.1). Passwords live in Supabase, never in Django."""

import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.mark.django_db
def test_create_user_normalizes_email_and_has_unusable_password():
    user = User.objects.create_user(email="Owner@Example.COM", full_name="مالك الخدمة")
    assert user.email == "owner@example.com"
    assert not user.has_usable_password()
    assert user.preferred_language == "ar"
    assert user.is_active and not user.is_staff


@pytest.mark.django_db
def test_email_is_unique_case_insensitively():
    User.objects.create_user(email="a@example.com")
    with pytest.raises(Exception):  # noqa: B017 - IntegrityError or ValidationError
        User.objects.create_user(email="A@example.com")


@pytest.mark.django_db
def test_create_user_requires_email():
    with pytest.raises(ValueError):
        User.objects.create_user(email="")


@pytest.mark.django_db
def test_create_superuser_is_staff_and_superuser_with_password():
    admin = User.objects.create_superuser(email="root@example.com", password="Str0ng-pass!")
    assert admin.is_staff and admin.is_superuser and admin.check_password("Str0ng-pass!")


@pytest.mark.django_db
def test_str_prefers_full_name():
    assert str(User.objects.create_user(email="x@example.com", full_name="Sara")) == "Sara"
    assert str(User.objects.create_user(email="y@example.com")) == "y@example.com"
