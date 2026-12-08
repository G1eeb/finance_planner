from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Budget


class BudgetDetailTests(TestCase):
    def test_planned_expense_calculation(self):
        budget = Budget.objects.create(month="2026-12", monthly_budget=100, current_expenses=50)
        url = reverse("budgets:detail", args=[budget.pk])
        self.assertContains(
            self.client.get(url), "<title>Бюджет на 2026-12 — Finance Planner</title>"
        )
        self.assertEqual(self.client.get(url, {"planned": "12.55"}).context["remaining_after"],
                         Decimal("37.45"))
        self.assertEqual(self.client.get(url, {"planned": "55"}).context["overspend"], 5)
        self.assertContains(self.client.get(url, {"planned": "NaN"}), "Некорректное значение")
        missing_url = reverse("budgets:detail", args=[budget.pk + 1])
        self.assertEqual(self.client.get(missing_url).status_code, 404)
