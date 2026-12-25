import pandas as pd

from finance.expense_calculator import calculate_total_categorical_expense, month_name, spending
from finance.planning import budget_status
from utils.money_utils import percent, rupees

SMALL_PAYMENT = 200          # rupees
MIN_CHANGE = 1000            # rupees: ignore smaller changes from the usual amount
MIN_PAYMENTS_TO_COMPARE = 8  # a type needs this many payments before one can be called unusual


def unusual_payments(data, month=None):
    """Payments far above what is normal for their type.

    "Far above" means more than three times the middle spread over the upper quarter (Q3 + 3 x IQR).
    """
    spent = spending(data.transactions)
    found = []
    for _, rows in spent.groupby("Type"):
        if len(rows) < MIN_PAYMENTS_TO_COMPARE:
            continue
        lower, middle, upper = rows["Amount"].quantile([0.25, 0.5, 0.75])
        limit = max(upper + 3 * (upper - lower), MIN_CHANGE)
        found.append(rows[rows["Amount"] > limit].assign(Usual=round(float(middle), 2)))
    result = pd.concat(found) if found else spent.head(0).assign(Usual=0.0)
    if month:
        result = result[result["Date"].dt.strftime("%Y-%m") == month]
    return result.sort_values("Amount", ascending=False)


def spending_changes(data, month):
    """This month's spending by type, compared with a usual month."""
    usual = data.usual_by_type(leave_out=month)
    if not usual:
        return []
    table = calculate_total_categorical_expense(data.month(month))
    spent = dict(zip(table["Type"], table["Amount"]))
    changes = [
        {"type": name, "spent": spent.get(name, 0.0), "usual": usual.get(name, 0.0),
         "change": round(spent.get(name, 0.0) - usual.get(name, 0.0), 2)}
        for name in sorted(set(spent) | set(usual))
    ]
    return sorted(changes, key=lambda row: row["change"], reverse=True)


def find_insights(data, month):
    """Short findings about one month, most important first. Each has a kind, a title and a detail."""
    rows = data.month(month)
    if rows.empty:
        return []
    name = month_name(month)
    flow = data.month_cashflow(month)
    is_full = month in set(data.full_months["month"])
    insights = []

    def add(kind, title, detail):
        insights.append({"kind": kind, "title": title, "detail": detail})

    if data.income > 0 and flow["left"] < 0:
        add("warning", f"You spent {rupees(-flow['left'], paise=False)} more than you earned",
            f"Spending in {name} was {rupees(flow['spent'])} against an income of {rupees(flow['income'])}.")

    for row in budget_status(data, month):
        if row["over"]:
            add("warning", f"{row['type']} is {rupees(-row['remaining'], paise=False)} over budget",
                f"You spent {rupees(row['spent'])} of a {rupees(row['limit'])} budget.")

    # A month that isn't complete would look low for no real reason.
    changes = spending_changes(data, month) if is_full else []
    if changes and changes[0]["change"] >= MIN_CHANGE:
        top = changes[0]
        add("warning", f"{top['type']} is up the most",
            f"You spent {rupees(top['spent'])}, which is {rupees(top['change'])} more than in a usual month.")

    unusual = unusual_payments(data, month)
    if len(unusual):
        top = unusual.iloc[0]
        add("info", f"Unusually large payment: {rupees(top['Amount'])} for {top['Type']}",
            f"Paid on {top['Date']:%d %B}. A typical {top['Type']} payment is {rupees(top['Usual'])}.")

    if changes and changes[-1]["change"] <= -MIN_CHANGE:
        low = changes[-1]
        add("good", f"{low['type']} is down the most",
            f"You spent {rupees(low['spent'])}, which is {rupees(-low['change'])} less than in a usual month.")

    if data.income > 0 and is_full and flow["savings_rate"] >= 20:
        add("good", f"You kept {percent(flow['savings_rate'])} of your income",
            f"{rupees(flow['left'])} was left over in {name}, including {rupees(flow['invested'])} invested.")

    small = spending(rows)
    small = small[small["Amount"] < SMALL_PAYMENT]
    if len(small) >= 5:
        add("info", f"{len(small)} small payments add up to {rupees(small['Amount'].sum(), paise=False)}",
            f"These are the payments under {rupees(SMALL_PAYMENT)} in {name}.")
    return insights
