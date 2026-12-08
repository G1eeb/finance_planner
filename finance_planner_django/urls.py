from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/login/", LoginView.as_view(next_page="homepage:index"), name="login"),
    path("accounts/logout/", LogoutView.as_view(next_page="homepage:index"), name="logout"),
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
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "homepage.views.page_not_found"
