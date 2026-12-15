from datetime import timedelta
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from categories.models import Category
from .models import Expense


class ExpenseFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Транспорт")
        cls.date = timezone.localdate()
        cls.user = get_user_model().objects.create_user("owner", password="test-password")

    def setUp(self):
        self.client.force_login(self.user)
        self.data = {"category": self.category.pk, "date": self.date, "amount": "125.50"}
        self.create = reverse("expenses:create")

    def test_create_and_update(self):
        create = self.client.get(self.create)
        self.assertContains(create, "multipart/form-data")
        self.assertContains(create, "<title>Новый расход — Finance Planner</title>")
        response = self.client.post(self.create, {**self.data, "owner": 999})
        expense = Expense.objects.get()
        self.assertEqual(expense.owner, self.user)
        self.assertRedirects(response, reverse("expenses:detail", args=[expense.pk]))
        edit = reverse("expenses:edit", args=[expense.pk])
        edit_page = self.client.get(edit)
        self.assertEqual(edit_page.context["form"].instance, expense)
        self.assertContains(edit_page, "<title>Редактировать расход — Finance Planner</title>")
        self.assertEqual(self.client.post(edit, self.data).status_code, 302)
        self.assertEqual(self.client.post(edit, {**self.data, "amount": 200}).status_code, 302)
        expense.refresh_from_db()
        self.assertEqual(expense.amount, 200)
        self.assertEqual(Expense.objects.count(), 1)

    def test_validation(self):
        response = self.client.post(self.create, {})
        self.assertIn("category", response.context["form"].errors)
        response = self.client.post(self.create, {
            **self.data, "date": self.date + timedelta(days=1), "amount": 0,
        })
        self.assertContains(response, "Дата расхода не может быть в будущем.")
        self.assertContains(response, "Сумма расхода должна быть больше нуля.")
        self.assertFalse(Expense.objects.exists())

    def test_duplicate_and_edit_conflict(self):
        existing = Expense.objects.create(**self.expense_values(125.50))
        other = Expense.objects.create(**self.expense_values(200))
        for url in (self.create, reverse("expenses:edit", args=[other.pk])):
            response = self.client.post(url, self.data)
            self.assertContains(
                response, "Активный расход с такой категорией, датой и суммой уже есть."
            )
        other.refresh_from_db()
        self.assertEqual(other.amount, 200)
        self.assertEqual(Expense.objects.count(), 2)
        missing_edit = reverse("expenses:edit", args=[existing.pk + 100])
        self.assertEqual(self.client.get(missing_edit).status_code, 404)

    def test_cancel_requires_post_and_csrf(self):
        expense = Expense.objects.create(**self.expense_values(125.50))
        cancel = reverse("expenses:cancel", args=[expense.pk])
        detail = reverse("expenses:detail", args=[expense.pk])
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        self.assertEqual(client.get(cancel).status_code, 405)
        self.assertEqual(client.post(cancel).status_code, 403)
        self.assertEqual(client.post(self.create, self.data).status_code, 403)
        edit = reverse("expenses:edit", args=[expense.pk])
        self.assertEqual(client.post(edit, self.data).status_code, 403)
        self.assertContains(client.get(detail), "csrfmiddlewaretoken")
        token = client.cookies["csrftoken"].value
        self.assertRedirects(client.post(cancel, {"csrfmiddlewaretoken": token}), detail)
        expense.refresh_from_db()
        self.assertEqual(expense.status, Expense.Status.CANCELLED)
        self.assertFalse(Expense.objects.active().exists())
        self.assertEqual(client.post(cancel, {"csrfmiddlewaretoken": token}).status_code, 302)
        self.assertEqual(self.client.post(self.create, self.data).status_code, 302)
        statistics = self.client.get(reverse("expenses:statistics"))
        self.assertEqual(statistics.context["stats"][0]["count"], 1)

    def test_filter_and_pagination(self):
        for amount in range(10, 17):
            Expense.objects.create(**self.expense_values(amount))
        other = Expense.objects.create(**self.expense_values(100))
        other.cancel()
        url = reverse("expenses:list")
        params = {
            "category": self.category.pk, "amount_min": "11", "sort": "amount",
            "date_from": self.date.isoformat(),
        }
        page = self.client.get(url, params)
        self.assertEqual(page.context["total_count"], 6)
        self.assertContains(page, "amount_min=11")
        self.assertContains(page, f"date_from={self.date.isoformat()}")
        self.assertContains(page, "<title>Расходы — Finance Planner</title>")
        second = self.client.get(url, {**params, "page": 2})
        self.assertEqual([expense.amount for expense in second.context["expenses"]], [16])
        self.assertEqual(self.client.get(url, {**params, "page": 3}).status_code, 404)
        self.assertEqual(self.client.get(url, {"page": "invalid"}).status_code, 404)
        self.assertContains(self.client.get(url, {"amount_min": 1000}), "Расходов не найдено.")
        self.assertEqual(self.client.get(url, {"status": "cancelled"}).context["total_count"], 1)
        self.assertContains(self.client.get(url, {"amount_min": 2, "amount_max": 1}),
                            "Минимальная сумма больше максимальной.")
        date_url = reverse("expenses:filter")
        self.assertContains(self.client.get(date_url, {"date_from": "invalid"}), "errorlist")
        response = self.client.get(date_url, {"date_from": self.date, "date_to": self.date})
        self.assertEqual(len(response.context["expenses"]), 7)

    def test_upload_and_admin_replace(self):
        self.client.force_login(get_user_model().objects.create_superuser("admin"))
        with TemporaryDirectory() as media, override_settings(MEDIA_ROOT=media):
            response = self.client.post(self.create, {
                **self.data, "receipt": SimpleUploadedFile("bad.png", b"invalid"),
            })
            self.assertIn("receipt", response.context["form"].errors)
            self.assertFalse(Expense.objects.exists())
            self.assertEqual(self.client.post(self.create, {
                **self.data, "receipt": self.image("first.png"), "note": "Чек",
            }).status_code, 302)
            expense = Expense.objects.get()
            original = expense.receipt.name
            self.assertTrue(expense.receipt.storage.exists(original))
            self.assertContains(self.client.get(reverse("expenses:detail", args=[expense.pk])),
                                expense.receipt.url)
            change = reverse("admin:expenses_expense_change", args=[expense.pk])
            response = self.client.post(change, {
                **self.data, "status": Expense.Status.ACTIVE, "receipt": self.image("second.png"),
            })
            self.assertEqual(response.status_code, 302)
            expense.refresh_from_db()
            self.assertNotEqual(expense.receipt.name, original)
            self.assertTrue(expense.receipt.storage.exists(expense.receipt.name))
            self.assertContains(self.client.get(reverse("expenses:detail", args=[expense.pk])),
                                expense.receipt.url)

    def expense_values(self, amount):
        return {"category": self.category, "date": self.date, "amount": amount, "owner": self.user}

    def test_login_and_owner_permissions(self):
        expense = Expense.objects.create(**self.expense_values(50))
        edit = reverse("expenses:edit", args=[expense.pk])
        cancel = reverse("expenses:cancel", args=[expense.pk])
        detail = reverse("expenses:detail", args=[expense.pk])
        client = Client()
        login = reverse("login")
        self.assertRedirects(client.get(self.create), f"{login}?next={self.create}")
        self.assertRedirects(client.get(detail), f"{login}?next={detail}")
        client.force_login(self.user)
        self.assertContains(
            client.get(detail), f"<title>Расход №{expense.pk} — Finance Planner</title>"
        )
        self.assertRedirects(client.post(login, {
            "username": "owner", "password": "test-password", "next": edit,
        }), edit)
        self.assertEqual(client.get(edit).status_code, 200)
        client.force_login(get_user_model().objects.create_user("other"))
        self.assertEqual(client.get(detail).status_code, 404)
        self.assertEqual(client.get(edit).status_code, 404)
        self.assertEqual(client.post(edit, self.data).status_code, 404)
        self.assertEqual(client.post(cancel).status_code, 404)
        self.assertEqual(client.get(reverse("expenses:list")).context["total_count"], 0)
        self.assertEqual(client.post(self.create, {**self.data, "amount": 50}).status_code, 302)
        expense.refresh_from_db()
        self.assertEqual(expense.status, Expense.Status.ACTIVE)

    def test_legacy_expense_management(self):
        expense = Expense.objects.create(**{**self.expense_values(50), "owner": None})
        edit = reverse("expenses:edit", args=[expense.pk])
        self.assertEqual(self.client.get(edit).status_code, 404)
        from django.contrib.auth.models import Group
        self.user.groups.add(Group.objects.get(name="Менеджеры расходов"))
        self.assertEqual(self.client.get(edit).status_code, 200)

    @staticmethod
    def image(name):
        buffer = BytesIO()
        Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
        return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")
