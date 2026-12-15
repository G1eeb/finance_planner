from django.conf import settings
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path

from users.forms import LoginForm
from expenses.views import expense_receipt

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", LoginView.as_view(
        next_page="homepage:index", authentication_form=LoginForm,
    ), name="login"),
    path("accounts/logout/", LogoutView.as_view(next_page="homepage:index"), name="logout"),
    path("accounts/", include("users.urls")),
    path("media/expenses/receipts/<path:filename>", expense_receipt),
    path("", include("homepage.urls")),
    path("incomes/", include("incomes.urls")),
    path("expenses/", include("expenses.urls")),
    path("budgets/", include("budgets.urls")),
]

if settings.DEBUG:
    import debug_toolbar
    urlpatterns = [
        path("__debug__/", include(debug_toolbar.urls)),
    ] + urlpatterns

handler404 = "homepage.views.page_not_found"
