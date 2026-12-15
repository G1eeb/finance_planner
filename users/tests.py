import re
from email import policy
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase, override_settings
from django.urls import reverse


User = get_user_model()


class AccountTests(TestCase):
    def setUp(self):
        self.password = "sample-Test-Password-27"
        self.data = {
            "username": "account", "name": "Имя", "email": "Account@example.test",
            "password1": self.password, "password2": self.password,
        }

    def test_registration_profile_and_password_change(self):
        register = reverse("users:register")
        self.assertContains(self.client.post(register, {
            **self.data, "password2": "wrong",
        }), "errorlist")
        self.assertRedirects(self.client.post(register, self.data), reverse("users:register_done"))
        user = User.objects.get(username="account")
        self.assertTrue(user.check_password(self.password))
        self.assertEqual(user.email, "account@example.test")

        duplicate = self.client.post(register, {**self.data, "username": "other"})
        self.assertFormError(duplicate.context["form"], "email",
                             "Этот адрес электронной почты уже используется.")

        profile = reverse("users:profile")
        self.assertRedirects(self.client.get(profile), f"{reverse('login')}?next={profile}")
        self.client.force_login(user)
        self.assertRedirects(self.client.post(reverse("users:profile_edit"), {
            "name": "Новое имя", "email": "new@example.test", "username": "injected",
            "is_superuser": True,
        }), profile)
        user.refresh_from_db()
        self.assertEqual(user.username, "account")
        self.assertFalse(user.is_superuser)
        self.assertContains(self.client.get(profile), "Новое имя")
        self.assertContains(self.client.get(profile), "new@example.test")

        change = reverse("users:password_change")
        new = "another-Test-Password-43"
        failed = self.client.post(change, {
            "old_password": "wrong", "new_password1": new, "new_password2": new,
        })
        self.assertIn("old_password", failed.context["form"].errors)
        success = self.client.post(change, {
            "old_password": self.password, "new_password1": new, "new_password2": new,
        })
        self.assertRedirects(success, reverse("users:password_change_done"))
        user.refresh_from_db()
        self.assertTrue(user.check_password(new))
        self.assertContains(self.client.get(profile), "Новое имя")

    def test_file_mail_and_one_time_reset_link(self):
        User.objects.create_user("account", email="account@example.test", password=self.password)
        reset = reverse("users:password_reset")
        done = reverse("users:password_reset_done")
        with TemporaryDirectory() as directory, override_settings(
            EMAIL_FILE_PATH=directory,
            EMAIL_BACKEND="django.core.mail.backends.filebased.EmailBackend",
        ):
            self.assertRedirects(self.client.post(reset, {"email": "unknown@example.test"}), done)
            self.assertFalse(list(Path(directory).iterdir()))
            self.assertRedirects(self.client.post(reset, {"email": "account@example.test"}), done)
            mail, = Path(directory).iterdir()
            message = BytesParser(policy=policy.default).parsebytes(mail.read_bytes())
            url = re.search(r"http://testserver/\S+", message.get_content()).group()
        original_path = urlsplit(url).path
        response = self.client.get(original_path, follow=True)
        self.assertContains(response, 'name="new_password1"')
        path = response.redirect_chain[-1][0]
        new = "another-Test-Password-43"
        self.assertRedirects(self.client.post(path, {
            "new_password1": new, "new_password2": new,
        }), reverse("users:password_reset_complete"))
        self.assertTrue(self.client.login(username="account", password=new))
        self.assertContains(self.client.get(original_path), "Ссылка недействительна")

    def test_group_and_direct_permissions(self):
        user = User.objects.create_user("account")
        self.client.force_login(user)
        self.assertNotContains(self.client.get("/"), "Менеджер")
        group = Group.objects.get(name="Менеджеры расходов")
        user.groups.add(group)
        self.assertContains(self.client.get("/"), "Менеджер")
        self.assertTrue(User.objects.get(pk=user.pk).has_perm("expenses.cancel_expense"))
        user.groups.remove(group)
        self.assertFalse(User.objects.get(pk=user.pk).has_perm("expenses.cancel_expense"))
        permission = Permission.objects.get(content_type__app_label="expenses",
                                            codename="cancel_expense")
        user.user_permissions.add(permission)
        self.assertTrue(User.objects.get(pk=user.pk).has_perm("expenses.cancel_expense"))
        user.user_permissions.remove(permission)
        self.assertFalse(User.objects.get(pk=user.pk).has_perm("expenses.cancel_expense"))
