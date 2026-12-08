"""View-функции приложения budgets (Django ORM)."""

from decimal import Decimal, InvalidOperation

from django.shortcuts import render
from django.views.generic import DetailView

from budgets.models import Budget
from finance_planner_django.mixins import DataMixin


def budgets(request):
    """Список бюджетов из БД через ORM."""
    budgets_list = Budget.objects.order_by("-month")
    return render(
        request,
        "budgets/budget_list.html",
        {"budgets": budgets_list},
    )


class BudgetDetailView(DataMixin, DetailView):
    model = Budget
    template_name = "budgets/budget_detail.html"
    context_object_name = "budget"
    pk_url_kwarg = "budget_id"

    def get_context_data(self, **kwargs):
        budget = self.object
        context = super().get_context_data(
            **kwargs, **self.get_mixin_context(title=f"Бюджет на {budget.month}"),
            remaining=budget.remaining, can_afford=None,
        )
        planned_raw = self.request.GET.get("planned")
        if not planned_raw:
            return context
        try:
            planned = Decimal(planned_raw)
            if not planned.is_finite() or planned < 0:
                raise InvalidOperation
            context["can_afford"] = budget.can_afford(planned)
            if context["can_afford"]:
                context["remaining_after"] = budget.remaining - planned
            else:
                context["overspend"] = planned - budget.remaining
        except InvalidOperation:
            context["error"] = "Некорректное значение планируемой траты."
        return context
