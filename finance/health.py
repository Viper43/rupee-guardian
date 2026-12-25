from finance.expense_calculator import is_loan
from finance.planning import budget_status

# Each part gives 0 to 25 points, in a straight line from the "none" value to the "full" value.
# These limits are common rules of thumb chosen for this app. It is not an official score.
PART_POINTS = 25
SAVINGS_RATE = {"none": 0, "full": 20}      # % of income left over
LOAN_SHARE = {"none": 50, "full": 30}       # % of income that goes to loan EMIs
BUDGETS_KEPT = {"none": 0, "full": 100}     # % of budgets not exceeded
EMERGENCY_MONTHS = {"none": 0, "full": 6}   # months of spending covered by savings


def _points(value, limits):
    share = (value - limits["none"]) / (limits["full"] - limits["none"])
    return round(max(0, min(share, 1)) * PART_POINTS, 1)


def health_score(data):
    """A score out of 100 from the parts that can be worked out, with the reason for each part."""
    full = data.full_months
    parts = []

    def add(name, value, limits, found, missing):
        known = value is not None
        parts.append({
            "part": name,
            "points": _points(value, limits) if known else None,
            "out_of": PART_POINTS,
            "why": found(value) if known else missing,
        })

    savings_rate = loan_share = kept = covered = None
    if len(full) and data.income > 0:
        savings_rate = float(full["left"].mean()) / data.income * 100
        rows = data.transactions[is_loan(data.transactions["Type"])]
        rows = rows[rows["Date"].dt.strftime("%Y-%m").isin(full["month"])]
        loan_share = float(rows["Amount"].sum()) / len(full) / data.income * 100
    if data.budgets and len(full):
        budget_month = full["month"].iloc[-1]
        statuses = budget_status(data, budget_month)
        kept = sum(not row["over"] for row in statuses) / len(statuses) * 100
    if data.savings is not None and data.average("spent"):
        covered = data.savings / data.average("spent")

    no_month = "Needs an income and at least one full month of entries."
    add("Money left over", savings_rate, SAVINGS_RATE,
        lambda value: f"You keep {value:.1f}% of your income on average. Full points from 20%.", no_month)
    add("Loan payments", loan_share, LOAN_SHARE,
        lambda value: f"EMIs take {value:.1f}% of your income. Full points at 30% or less, none from 50%.", no_month)
    add("Budgets kept", kept, BUDGETS_KEPT,
        lambda value: f"You kept {value:.0f}% of your budgets in the last full month.",
        "Add budgets in Settings to include this.")
    add("Emergency savings", covered, EMERGENCY_MONTHS,
        lambda value: f"Your savings cover {value:.1f} months of spending. Full points from 6 months.",
        "Enter your savings in Settings to include this.")

    known = [part for part in parts if part["points"] is not None]
    score = round(sum(part["points"] for part in known) / (len(known) * PART_POINTS) * 100) if known else None
    if score is None:
        label = "Not enough data"
    else:
        label = "Strong" if score >= 75 else "Fair" if score >= 50 else "Needs attention"
    return {"score": score, "label": label, "parts_known": len(known), "parts": parts}
