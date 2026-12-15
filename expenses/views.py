"""Представления для просмотра и учёта расходов."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, F, Q, Sum
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from categories.models import Category
from finance_planner_django.mixins import DataMixin
from .forms import ExpenseDateForm, ExpenseFilterForm, ExpenseForm
from .models import Expense


class ExpenseListView(DataMixin, LoginRequiredMixin, ListView):
    model = Expense
    template_name = "expenses/expense_list.html"
    context_object_name = "expenses"
    title_page = "Расходы"
    allow_empty = True
    ordering = ("-date", "pk")
    sort_fields = {"category": "category__name", "-category": "-category__name"}
    extra_context = {"page_description": "Поиск и статистика по расходам."}

    def get_queryset(self):
        params = self.request.GET.copy()
        params.pop(self.page_kwarg, None)
        self.filter_form = ExpenseFilterForm(
            params or None, initial={"status": Expense.Status.ACTIVE},
        )
        qs = super().get_queryset().accessible_to(self.request.user).select_related("category")
        if not self.filter_form.is_bound:
            return qs.active()
        if not self.filter_form.is_valid():
            return qs.none()

        data = self.filter_form.cleaned_data
        status = data["status"] or Expense.Status.ACTIVE
        if status != "all":
            qs = qs.filter(status=status)
        if data["q"]:
            qs = qs.filter(category__name__icontains=data["q"])
        if data["search_q"]:
            qs = qs.filter(Q(category__name__icontains=data["search_q"]) | Q(amount__gte=50000))
        if data["exclude_category"] is not None:
            qs = qs.exclude(category=data["exclude_category"])
        filters = {
            "category": data["category"],
            "amount__gte": data["amount_min"],
            "amount__lte": data["amount_max"],
            "date__gte": data["date_from"],
            "date__lte": data["date_to"],
        }
        qs = qs.filter(**{key: value for key, value in filters.items() if value is not None})
        sort = data["sort"] or self.ordering[0]
        return qs.order_by(self.sort_fields.get(sort, sort), "pk")

    def get_context_data(self, **kwargs):
        totals = self.object_list.aggregate(total=Sum("amount"), count=Count("pk"))
        return super().get_context_data(
            **kwargs, form=self.filter_form, total_count=totals["count"],
            total_sum=totals["total"] or 0,
        )


class ExpenseDetailView(DataMixin, LoginRequiredMixin, DetailView):
    queryset = Expense.objects.select_related("category", "owner")
    template_name = "expenses/expense_detail.html"
    context_object_name = "expense"
    pk_url_kwarg = "expense_id"

    def get_queryset(self):
        return super().get_queryset().accessible_to(self.request.user)

    def get_context_data(self, **kwargs):
        user = self.request.user
        own = self.object.owner_id == user.pk
        return super().get_context_data(**kwargs, **self.get_mixin_context(
            title=f"Расход №{self.object.pk}",
            can_edit=own or user.has_perm("expenses.change_expense"),
            can_cancel=own or user.has_perm("expenses.cancel_expense"),
        ))


@login_required
def expense_filter(request):
    form = ExpenseDateForm(request.GET or None)
    results = None
    if form.is_bound and form.is_valid():
        results = Expense.objects.active().accessible_to(request.user).filter(
            date__range=(form.cleaned_data["date_from"], form.cleaned_data["date_to"]),
        ).select_related("category").order_by("-date", "pk")
    return render(request, "expenses/expense_filter.html", {"form": form, "expenses": results})


def expense_statistics(request):
    expenses = Expense.objects.active().accessible_to(request.user)
    stats = (
        expenses
        .values(category_name=F("category__name"))
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )
    categories_without = Category.objects.exclude(
        expenses__in=expenses,
    ).order_by("name")
    return render(request, "expenses/expense_statistics.html", {
        "stats": stats,
        "categories_without": categories_without,
    })


class ExpenseFormMixin:
    model = Expense
    form_class = ExpenseForm
    template_name = "expenses/expense_form.html"
    http_method_names = ["get", "post", "head", "options"]

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["owner"] = self.object.owner if self.object else self.request.user
        return kwargs

    def get_success_url(self):
        return reverse("expenses:detail", kwargs={"expense_id": self.object.pk})

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Расход сохранён.")
        return response


class ExpenseCreateView(DataMixin, LoginRequiredMixin, ExpenseFormMixin, CreateView):
    title_page = "Новый расход"

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class ExpenseUpdateView(DataMixin, LoginRequiredMixin, ExpenseFormMixin, UpdateView):
    title_page = "Редактировать расход"
    pk_url_kwarg = "expense_id"

    def get(self, request, *args, **kwargs):
        return self.handle_form(request, super().get, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        return self.handle_form(request, super().post, *args, **kwargs)

    def handle_form(self, request, handler, *args, **kwargs):
        self.object = super().get_object()
        if self.object.status != Expense.Status.ACTIVE:
            messages.info(request, "Отменённый расход нельзя редактировать.")
            return redirect(self.get_success_url())
        return handler(request, *args, **kwargs)

    def get_queryset(self):
        return super().get_queryset().accessible_to(self.request.user, "change_expense")

    def get_object(self, queryset=None):
        return self.object

    def form_valid(self, form):
        self.object = form.save(commit=False)
        self.object.save(update_fields=form.Meta.fields)
        messages.success(self.request, "Расход сохранён.")
        return redirect(self.get_success_url())


@require_POST
@login_required
def expense_cancel(request, expense_id):
    queryset = Expense.objects.accessible_to(request.user, "cancel_expense")
    expense = get_object_or_404(queryset, pk=expense_id)
    if expense.cancel():
        messages.success(request, "Расход отменён.")
    if Expense.objects.accessible_to(request.user).filter(pk=expense.pk).exists():
        return redirect("expenses:detail", expense_id=expense.pk)
    return redirect("expenses:list")


@login_required
def expense_receipt(request, filename):
    receipts = Expense.objects.accessible_to(request.user)
    receipts = receipts | Expense.objects.accessible_to(request.user, "change_expense")
    expense = receipts.filter(receipt=f"expenses/receipts/{filename}").first()
    if expense is None:
        raise Http404
    try:
        return FileResponse(
            expense.receipt.open("rb"), headers={"Cache-Control": "private, no-store"},
        )
    except FileNotFoundError as error:
        raise Http404 from error
