from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from .forms import ProfileForm, RegistrationForm


class RegisterView(CreateView):
    form_class = RegistrationForm
    template_name = "registration/account_form.html"
    extra_context = {"title": "Регистрация", "submit_label": "Зарегистрироваться"}
    success_url = reverse_lazy("users:register_done")


class ProfileView(LoginRequiredMixin, TemplateView):
    template_name = "registration/profile.html"
    extra_context = {"title": "Мой профиль"}


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    form_class = ProfileForm
    template_name = "registration/account_form.html"
    extra_context = {"title": "Редактирование профиля", "submit_label": "Сохранить"}
    success_url = reverse_lazy("users:profile")

    def get_object(self, queryset=None):
        return self.request.user
