from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse
from django.views.generic import TemplateView


class HomepageTests(SimpleTestCase):
    def test_homepage_template(self):
        response = self.client.get(reverse("homepage:index"))
        self.assertIs(response.resolver_match.func.view_class, TemplateView)
        self.assertContains(response, reverse("expenses:list"))
        self.assertTemplateUsed(response, "homepage/index.html")


class AccountNavigationTests(TestCase):
    def test_login_and_logout_from_navigation(self):
        get_user_model().objects.create_user("test-owner", password="test-password")
        client = Client(enforce_csrf_checks=True)
        home, login, logout = (reverse(name) for name in ("homepage:index", "login", "logout"))

        guest_page = client.get(home)
        self.assertContains(guest_page, f'href="{login}"')
        self.assertNotContains(guest_page, f'action="{logout}"')

        client.get(login)
        response = client.post(login, {
            "username": "test-owner", "password": "test-password",
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        })
        self.assertRedirects(response, home)
        account_page = client.get(home)
        self.assertContains(account_page, "Аккаунт: test-owner")
        self.assertContains(account_page, f'action="{logout}"')

        self.assertEqual(client.get(logout).status_code, 405)
        self.assertEqual(client.post(logout).status_code, 403)
        response = client.post(logout, {
            "csrfmiddlewaretoken": client.cookies["csrftoken"].value,
        }, follow=True)
        self.assertRedirects(response, home)
        self.assertContains(response, f'href="{login}"')
        self.assertNotContains(response, "test-owner")
