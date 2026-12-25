import calendar

import pandas as pd

# Money put into these types is still yours, so it counts as savings and not as spending.
SAVING_WORDS = r"\b(?:invest\w*|mutual funds?|sip)\b"
LOAN_WORDS = r"\b(?:emi|loans?)\b"


def is_saving(types):
    return types.str.contains(SAVING_WORDS, case=False, regex=True)


def is_loan(types):
    return types.str.contains(LOAN_WORDS, case=False, regex=True)


def spending(transactions):
    return transactions[~is_saving(transactions["Type"])]


def in_month(transactions, month):
    """The transactions of one month, written as "2026-10"."""
    return transactions[transactions["Date"].dt.strftime("%Y-%m") == str(month)]


def month_name(month):
    """2026-10 -> October 2026"""
    year, number = str(month).split("-")
    return f"{calendar.month_name[int(number)]} {year}"


def calculate_expense(transactions):
    spent = spending(transactions)
    total = float(spent["Amount"].sum())
    return {
        "total_expense": round(total, 2),
        "total_invested": round(float(transactions["Amount"].sum()) - total, 2),
        "category_wise_total": spent.groupby("Type")["Amount"].sum().round(2).to_dict(),
        "transaction_count": len(spent),
    }


def calculate_total_monthly_expense(transactions):
    """One entry for each month from the first to the last, including months with nothing in them."""
    if transactions.empty:
        return []
    months = pd.period_range(transactions["Date"].min(), transactions["Date"].max(), freq="M")
    return [{"month": str(month), **calculate_expense(in_month(transactions, month))} for month in months]


def calculate_total_categorical_expense(transactions):
    """Spending by type, largest first, with each type's share of the total."""
    spent = spending(transactions)
    table = spent.groupby("Type")["Amount"].agg(Amount="sum", Payments="count").reset_index()
    total = table["Amount"].sum()
    table["Share"] = (table["Amount"] / total * 100).round(1) if total else 0.0
    table["Amount"] = table["Amount"].round(2)
    return table.sort_values("Amount", ascending=False).reset_index(drop=True)
