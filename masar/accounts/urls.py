from django.urls import path

from . import user_views, views

app_name = "accounts"

urlpatterns = [
    path("auth/login/", views.login_view, name="login"),
    path("auth/logout/", views.logout_view, name="logout"),
    path("auth/forgot-password/", views.forgot_password_view, name="forgot_password"),
    path("auth/set-password/", views.set_password_view, name="set_password"),
    path("auth/change-password/", views.change_password_view, name="change_password"),
    path("profile/", user_views.profile, name="profile"),
    path("users/", user_views.user_list, name="user_list"),
    path("users/invite/", user_views.user_invite, name="user_invite"),
    path("users/<int:pk>/edit/", user_views.user_edit, name="user_edit"),
    path("users/<int:pk>/deactivate/", user_views.user_deactivate, name="user_deactivate"),
    path("users/<int:pk>/reactivate/", user_views.user_reactivate, name="user_reactivate"),
    path("users/<int:pk>/resend-invite/", user_views.user_resend_invite, name="user_resend_invite"),
]
