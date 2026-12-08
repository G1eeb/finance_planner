from django.urls import path
from . import views

app_name = "expenses"

urlpatterns = [
    path("", views.ExpenseListView.as_view(), name="list"),
    path("filter/", views.expense_filter, name="filter"),
    path("statistics/", views.expense_statistics, name="statistics"),
    path("create/", views.ExpenseCreateView.as_view(), name="create"),
    path("<int:expense_id>/", views.ExpenseDetailView.as_view(), name="detail"),
    path("<int:expense_id>/edit/", views.ExpenseUpdateView.as_view(), name="edit"),
    path("<int:expense_id>/cancel/", views.expense_cancel, name="cancel"),
]
