"""Представления для просмотра и учёта расходов."""

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, F, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from categories.models import Category
from .forms import ExpenseDateForm, ExpenseFilterForm, ExpenseForm
from .models import Expense


def expenses(request):
    params = request.GET.copy()
    params.pop("page", None)
    form = ExpenseFilterForm(params or None, initial={"status": Expense.Status.ACTIVE})
    qs = Expense.objects.select_related("category")
    if form.is_bound and form.is_valid():
        data = form.cleaned_data
        status = data["status"] or Expense.Status.ACTIVE
        if status != "all":
            qs = qs.filter(status=status)
        if data["q"]:
            qs = qs.filter(category__name__icontains=data["q"])
        if data["search_q"]:
            qs = qs.filter(Q(category__name__icontains=data["search_q"]) | Q(amount__gte=50000))
        if data["category"] is not None:
            qs = qs.filter(category=data["category"])
        if data["exclude_category"] is not None:
            qs = qs.exclude(category=data["exclude_category"])
        if data["amount_min"] is not None:
            qs = qs.filter(amount__gte=data["amount_min"])
        if data["amount_max"] is not None:
            qs = qs.filter(amount__lte=data["amount_max"])
        sort = data["sort"] or "-date"
        category_sort = {"category": "category__name", "-category": "-category__name"}
        qs = qs.order_by(category_sort.get(sort, sort), "pk")
    elif form.is_bound:
        qs = qs.none()
    else:
        qs = qs.active().order_by("-date", "pk")

    totals = qs.aggregate(total=Sum("amount"), count=Count("pk"))
    page = Paginator(qs, 5).get_page(request.GET.get("page"))
    query = params.urlencode()
    return render(request, "expenses/expense_list.html", {
        "form": form,
        "expenses": page,
        "page_obj": page,
        "page_url_prefix": f"?{query}&" if query else "?",
        "total_sum": totals["total"] or 0,
        "total_count": totals["count"],
    })


def expense_detail(request, expense_id):
    expense = get_object_or_404(Expense.objects.select_related("category"), pk=expense_id)
    return render(request, "expenses/expense_detail.html", {"expense": expense})


def expense_filter(request):
    form = ExpenseDateForm(request.GET or None)
    results = None
    if form.is_bound and form.is_valid():
        results = Expense.objects.active().select_related("category").filter(
            date__range=(form.cleaned_data["date_from"], form.cleaned_data["date_to"]),
        ).order_by("-date", "pk")
    return render(request, "expenses/expense_filter.html", {"form": form, "expenses": results})


def expense_statistics(request):
    stats = (
        Expense.objects.active()
        .values(category_name=F("category__name"))
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )
    categories_without = Category.objects.exclude(
        expenses__status=Expense.Status.ACTIVE,
    ).order_by("name")
    return render(request, "expenses/expense_statistics.html", {
        "stats": stats,
        "categories_without": categories_without,
    })


@require_http_methods(["GET", "POST"])
def expense_create(request):
    return expense_form(request)


@require_http_methods(["GET", "POST"])
def expense_edit(request, expense_id):
    expense = get_object_or_404(Expense, pk=expense_id)
    if expense.status != Expense.Status.ACTIVE:
        messages.info(request, "Отменённый расход нельзя редактировать.")
        return redirect("expenses:detail", expense_id=expense.pk)
    return expense_form(request, expense)


def expense_form(request, expense=None):
    if request.method == "POST":
        form = ExpenseForm(request.POST, request.FILES, instance=expense)
        if form.is_valid():
            if expense is None:
                saved = form.save()
            else:
                saved = form.save(commit=False)
                saved.save(update_fields=form.Meta.fields)
            messages.success(request, "Расход сохранён.")
            return redirect("expenses:detail", expense_id=saved.pk)
    else:
        form = ExpenseForm(instance=expense)
    return render(request, "expenses/expense_form.html", {"form": form, "expense": expense})


@require_POST
def expense_cancel(request, expense_id):
    expense = get_object_or_404(Expense, pk=expense_id)
    if expense.cancel():
        messages.success(request, "Расход отменён.")
    return redirect("expenses:detail", expense_id=expense.pk)
