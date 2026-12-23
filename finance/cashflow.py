from finance.expense_calculator import calculate_expense

def cashflow(transactions):
    total_expense = calculate_expense(transactions)
    return total_expense