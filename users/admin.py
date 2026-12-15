from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from expenses.models import Expense
from .models import User


class ExpenseInline(admin.TabularInline):
    model = Expense
    fields = ("date", "category", "amount", "status")
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("category")

    def has_add_permission(self, request, obj=None):
        return False


if not User._meta.swapped:
    @admin.register(User)
    class CustomUserAdmin(UserAdmin):
        list_display = ("username", "name", "email", "is_staff", "is_active")
        search_fields = ("username", "name", "email")
        fieldsets = UserAdmin.fieldsets + (("Профиль", {"fields": ("name",)}),)
        add_fieldsets = UserAdmin.add_fieldsets + (("Профиль", {"fields": ("name", "email")}),)
        inlines = (ExpenseInline,)
