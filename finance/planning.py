import math
from datetime import date

import pandas as pd

from finance.expense_calculator import spending

# Savings to leave untouched when buying something: three months of normal spending.
RESERVE_MONTHS = 3


def budget_status(data, month):
    """Each budget compared with that month's spending, most used first."""
    spent = spending(data.month(month)).groupby("Type")["Amount"].sum()
    rows = []
    for name, limit in data.budgets.items():
        used = round(float(spent.get(name, 0)), 2)
        rows.append({
            "type": name,
            "limit": limit,
            "spent": used,
            "remaining": round(limit - used, 2),
            "used_percent": round(used / limit * 100, 1),
            "over": used > limit,
        })
    return sorted(rows, key=lambda row: row["used_percent"], reverse=True)


def months_until(target_date, today):
    """Whole months to save in. A date later this month counts as one month."""
    if target_date <= today:
        return 0
    return max(1, (target_date.year - today.year) * 12 + target_date.month - today.month)


def goal_plan(data, target, saved, target_date):
    """How much to save each month, compared with what is normally left over."""
    remaining = round(max(target - saved, 0), 2)
    months = months_until(target_date, data.today)
    spare, with_investments = data.average("left_after_investing"), data.average("left")
    needed = round(remaining / months, 2) if months else remaining

    if remaining == 0:
        status = "reached"
    elif months == 0:
        status = "date passed"
    elif spare is None:
        status = "unknown"
    elif needed <= spare:
        status = "on track"
    elif needed <= with_investments:
        status = "only by investing less"
    else:
        status = "needs more than is left over"
    return {
        "target": target,
        "saved": saved,
        "remaining": remaining,
        "progress_percent": round(min(saved / target, 1) * 100, 1) if target else 100.0,
        "months_left": months,
        "needed_each_month": needed,
        "spare_each_month": spare,
        "left_each_month_before_investing": with_investments,
        "status": status,
    }


def saved_goal_plans(data):
    return [
        {"name": goal["name"], "date": goal["date"],
         **goal_plan(data, goal["target"], goal["saved"], date.fromisoformat(goal["date"]))}
        for goal in data.goals
    ]


def months_to_save(amount, each_month):
    if amount <= 0:
        return 0
    if each_month is None or each_month <= 0:
        return None
    return math.ceil(amount / each_month)


def can_afford(data, price):
    """Can it be paid from savings today, and if not, how long would saving up take?"""
    spare, with_investments = data.average("left_after_investing"), data.average("left")
    average_spent = data.average("spent")
    reserve = round(average_spent * RESERVE_MONTHS, 2) if average_spent is not None else None
    usable = None
    if data.savings is not None and reserve is not None:
        usable = round(max(data.savings - reserve, 0), 2)

    short_by = round(max(price - (usable or 0), 0), 2)
    if usable is not None and short_by == 0:
        verdict = "yes, from savings"
    elif spare is None:
        verdict = "unknown"
    elif price <= spare:
        verdict = "yes, from one normal month"
    elif months_to_save(short_by, with_investments) is None:
        verdict = "no, nothing is normally left over"
    else:
        verdict = "not today, save up first"
    return {
        "price": price,
        "verdict": verdict,
        "savings": data.savings,
        "reserve_to_keep": reserve,
        "savings_usable": usable,
        "still_to_save": short_by,
        "spare_each_month": spare,
        "months_to_save": months_to_save(short_by, spare),
        "left_each_month_before_investing": with_investments,
        "months_to_save_if_not_investing": months_to_save(short_by, with_investments),
    }


def project_savings(data, months):
    """Savings after each coming month, if every month were like the average, best or worst so far.

    It includes money put into investments and assumes no returns on it.
    """
    if data.full_months.empty:
        return pd.DataFrame(columns=["month", "average", "best", "worst"])
    left = data.full_months["left"]
    start = data.savings or 0
    this_month = pd.Period(data.today, freq="M")
    return pd.DataFrame([
        {
            "month": str(this_month + step),
            "average": round(start + float(left.mean()) * step, 2),
            "best": round(start + float(left.max()) * step, 2),
            "worst": round(start + float(left.min()) * step, 2),
        }
        for step in range(months + 1)
    ])
