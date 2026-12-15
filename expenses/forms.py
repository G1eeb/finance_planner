from django import forms
from django.utils import timezone

from categories.models import Category
from .models import Expense


SORT_FIELDS = {
    "-date": "Дата ↓",
    "date": "Дата ↑",
    "-amount": "Сумма ↓",
    "amount": "Сумма ↑",
    "category": "Категория А–Я",
    "-category": "Категория Я–А",
}

DATE_WIDGET = forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
NUMBER_WIDGET = forms.NumberInput(attrs={"step": "0.01"})


class StyledFields:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css_class = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs["class"] = css_class


class ExpenseFilterForm(StyledFields, forms.Form):
    q = forms.CharField(label="Поиск по категории", required=False)
    search_q = forms.CharField(
        label="Расширенный поиск", required=False,
        help_text="Категория содержит запрос или сумма не меньше 50 000 руб.",
    )
    category = forms.ModelChoiceField(
        label="Категория", queryset=Category.objects.all(), required=False,
    )
    exclude_category = forms.ModelChoiceField(
        label="Исключить категорию", queryset=Category.objects.all(), required=False,
    )
    date_from = forms.DateField(label="Дата с", required=False, widget=DATE_WIDGET)
    date_to = forms.DateField(label="Дата по", required=False, widget=DATE_WIDGET)
    amount_min = forms.DecimalField(
        label="Сумма от", required=False, max_digits=12, decimal_places=2, widget=NUMBER_WIDGET,
    )
    amount_max = forms.DecimalField(
        label="Сумма до", required=False, max_digits=12, decimal_places=2, widget=NUMBER_WIDGET,
    )
    sort = forms.ChoiceField(label="Сортировка", choices=SORT_FIELDS.items(), required=False)
    status = forms.ChoiceField(
        label="Статус", choices=(*Expense.Status.choices, ("all", "Все записи")),
        required=False,
    )

    def clean(self):
        data = super().clean()
        minimum, maximum = data.get("amount_min"), data.get("amount_max")
        if minimum is not None and maximum is not None and minimum > maximum:
            raise forms.ValidationError("Минимальная сумма больше максимальной.")
        start, end = data.get("date_from"), data.get("date_to")
        if start is not None and end is not None and start > end:
            raise forms.ValidationError("Дата начала периода позже даты окончания.")
        return data


class ExpenseDateForm(StyledFields, forms.Form):
    date_from = forms.DateField(label="Дата с", widget=DATE_WIDGET)
    date_to = forms.DateField(label="Дата по", widget=DATE_WIDGET)

    def clean(self):
        data = super().clean()
        start, end = data.get("date_from"), data.get("date_to")
        if start is not None and end is not None and start > end:
            raise forms.ValidationError("Дата начала периода позже даты окончания.")
        return data


class ExpenseForm(StyledFields, forms.ModelForm):
    def __init__(self, *args, owner, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner

    class Meta:
        model = Expense
        fields = ("amount", "category", "date", "note", "receipt")
        widgets = {
            "date": DATE_WIDGET,
            "amount": NUMBER_WIDGET,
            "note": forms.Textarea(attrs={"rows": 3}),
        }
        help_texts = {
            "date": "Укажите дату фактического расхода.",
            "receipt": "Допустимы JPEG, PNG и WebP. Максимум 5 МБ.",
        }

    def clean_amount(self):
        amount = self.cleaned_data["amount"]
        if amount <= 0:
            raise forms.ValidationError("Сумма расхода должна быть больше нуля.")
        return amount

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date > timezone.localdate():
            raise forms.ValidationError("Дата расхода не может быть в будущем.")
        return date

    def clean_receipt(self):
        receipt = self.cleaned_data.get("receipt")
        if "receipt" in self.files:
            if receipt.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Размер изображения превышает 5 МБ.")
            if receipt.image.format not in {"JPEG", "PNG", "WEBP"}:
                raise forms.ValidationError("Загрузите изображение JPEG, PNG или WebP.")
        return receipt

    def clean(self):
        data = super().clean()
        fields = ("amount", "category", "date")
        if all(field in data for field in fields):
            matches = Expense.objects.active().filter(
                owner=self.owner, **{field: data[field] for field in fields},
            )
            if matches.exclude(pk=self.instance.pk).exists():
                raise forms.ValidationError(
                    "Активный расход с такой категорией, датой и суммой уже есть."
                )
        return data
