"""Django-модели приложения expenses."""

from django.conf import settings
from django.db import models

from categories.models import Category


class ExpenseQuerySet(models.QuerySet):
    def active(self):
        return self.filter(status=Expense.Status.ACTIVE)

    def accessible_to(self, user, permission="view_expense"):
        if not user.is_authenticated:
            return self.none()
        if user.has_perm(f"expenses.{permission}"):
            return self
        return self.filter(owner=user)


class Expense(models.Model):
    """Расход — списание денежных средств."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Активный"
        CANCELLED = "cancelled", "Отменённый"

    objects = ExpenseQuerySet.as_manager()

    amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        verbose_name="Сумма",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="expenses",
        verbose_name="Категория",
    )
    date = models.DateField(
        verbose_name="Дата",
    )
    status = models.CharField(
        "Статус", max_length=9, choices=Status.choices, default=Status.ACTIVE,
    )
    note = models.TextField("Комментарий", blank=True, max_length=500)
    receipt = models.ImageField("Изображение чека", upload_to="expenses/receipts/", blank=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, editable=False, related_name="owned_expenses",
        verbose_name="Владелец",
    )

    def cancel(self):
        return bool(
            type(self).objects.active().filter(pk=self.pk).update(status=self.Status.CANCELLED)
        )

    class Meta:
        ordering = ["-date"]
        verbose_name = "Расход"
        verbose_name_plural = "Расходы"
        permissions = [("cancel_expense", "Может отменять любые расходы")]

    def __str__(self):
        return f"{self.amount} — {self.category}"
