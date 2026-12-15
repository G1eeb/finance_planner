from django.contrib.auth import views as auth
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView

from .views import ProfileUpdateView, ProfileView, RegisterView


app_name = "users"


def account_form(view, title, submit_label, **kwargs):
    return view.as_view(
        template_name="registration/account_form.html",
        extra_context={"title": title, "submit_label": submit_label},
        **kwargs,
    )


def confirmation(title, message):
    return TemplateView.as_view(
        template_name="registration/account_done.html",
        extra_context={"title": title, "message": message},
    )


urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("register/done/", confirmation(
        "Регистрация завершена", "Учётная запись создана. Теперь можно войти.",
    ), name="register_done"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("profile/edit/", ProfileUpdateView.as_view(), name="profile_edit"),
    path("password/change/", account_form(
        auth.PasswordChangeView, "Смена пароля", "Сменить пароль",
        success_url=reverse_lazy("users:password_change_done"),
    ), name="password_change"),
    path("password/change/done/", confirmation(
        "Пароль изменён", "Новый пароль сохранён.",
    ), name="password_change_done"),
    path("password/reset/", account_form(
        auth.PasswordResetView, "Восстановление пароля", "Отправить ссылку",
        success_url=reverse_lazy("users:password_reset_done"),
        email_template_name="registration/password_reset_email.html",
        subject_template_name="registration/password_reset_subject.txt",
    ), name="password_reset"),
    path("password/reset/done/", confirmation(
        "Запрос получен", "Если адрес связан с активным аккаунтом, отправлена ссылка для сброса.",
    ), name="password_reset_done"),
    path("password/reset/<uidb64>/<token>/", account_form(
        auth.PasswordResetConfirmView, "Новый пароль", "Сохранить пароль",
        success_url=reverse_lazy("users:password_reset_complete"),
    ), name="password_reset_confirm"),
    path("password/reset/complete/", confirmation(
        "Пароль восстановлен", "Новый пароль сохранён. Теперь можно войти.",
    ), name="password_reset_complete"),
]
