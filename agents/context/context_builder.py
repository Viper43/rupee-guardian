from utils.money_utils import rupees


def build_context(data):
    """What the AI needs in order to pick a calculation. It holds no transactions and no name."""
    return {
        "today": data.today.isoformat(),
        "months_with_data": data.months,
        "complete_months": data.full_months["month"].tolist(),
        "latest_month": data.latest_month,
        "types": data.types,
        "monthly_income": rupees(data.income),
        "savings_entered": data.savings is not None,
        "budgets_set_for": list(data.budgets),
        "goals": [goal["name"] for goal in data.goals],
    }
