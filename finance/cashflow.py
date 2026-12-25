import calendar
from datetime import date

import pandas as pd

from finance.expense_calculator import calculate_expense, calculate_total_monthly_expense, in_month

# A month counts as fully recorded when it is over and has entries near both ends.
EDGE_DAYS = 7


def cashflow(transactions, income):
    """What came in, what was spent and what was left. Investments are part of what was left."""
    expense = calculate_expense(transactions)
    left = income - expense["total_expense"]
    return {
        "income": round(income, 2),
        "spent": expense["total_expense"],
        "left": round(left, 2),
        "invested": expense["total_invested"],
        "left_after_investing": round(left - expense["total_invested"], 2),
        "savings_rate": round(left / income * 100, 1) if income > 0 else None,
    }


def is_full_month(transactions, month, today=None):
    days = in_month(transactions, month)["Date"].dt.day
    year, number = map(int, str(month).split("-"))
    last_day = calendar.monthrange(year, number)[1]
    is_over = date(year, number, last_day) < (today or date.today())
    return bool(is_over and len(days) and days.min() <= EDGE_DAYS and days.max() > last_day - EDGE_DAYS)


def monthly_cashflow(transactions, income, today=None):
    """One row per month. "full" says whether the month is complete enough to use in averages."""
    rows = []
    for summary in calculate_total_monthly_expense(transactions):
        month = summary["month"]
        rows.append({
            "month": month,
            **cashflow(in_month(transactions, month), income),
            "full": is_full_month(transactions, month, today),
        })
    columns = ["month", "income", "spent", "left", "invested", "left_after_investing", "savings_rate", "full"]
    return pd.DataFrame(rows, columns=columns)
