def navigation_context(request):
    return {"is_expense_manager": request.user.has_perm("expenses.change_expense")}
