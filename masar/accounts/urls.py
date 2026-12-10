from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("forgot-password/", views.forgot_password_view, name="forgot_password"),
    path("set-password/", views.set_password_view, name="set_password"),
    path("change-password/", views.change_password_view, name="change_password"),
]
