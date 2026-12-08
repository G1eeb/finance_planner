"""View-функции приложения homepage."""

from django.shortcuts import render


def page_not_found(request, exception):
    """Кастомная страница 404."""
    return render(request, "404.html", status=404)
