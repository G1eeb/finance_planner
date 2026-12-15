"""View-функции приложения homepage."""

from django.shortcuts import render


def csrf_failure(request, reason=""):
    return render(request, "403_csrf.html", status=403)


def page_not_found(request, exception):
    """Кастомная страница 404."""
    return render(request, "404.html", status=404)
