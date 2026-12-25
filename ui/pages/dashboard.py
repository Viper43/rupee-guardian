from datetime import datetime

import streamlit as st

from finance.expense_calculator import calculate_total_categorical_expense, month_name
from finance.insights import find_insights
from finance.money_data import load_money_data
from finance.planning import budget_status
from finance.routes import best_route_in_short, compare_routes
from ui import charts
from ui.common import month_picker, month_warning, page_title
from ui.style import cards, insight_list, meter
from utils.money_utils import percent, rupees

data = load_money_data()
hour = datetime.now().hour
greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
name = data.settings["name"]

heading, picker = st.columns([3, 1], vertical_alignment="bottom")
with heading:
    page_title(f"{greeting}, {name}!" if name else f"{greeting}!",
               "Track your expenses, stay on budget, and reach your goals.")
with picker:
    month = month_picker(data)

if data.transactions.empty:
    st.info("There are no entries yet. Add your first one on the Add Expense page.")
    st.stop()

month_warning(data, month)
flow = data.month_cashflow(month)
budgets = budget_status(data, month)
over = sum(row["over"] for row in budgets)
if not budgets:
    budget_card = ("budget", "Monthly budget", "Not set", "My Plan can suggest one")
elif over:
    budget_card = ("budget", "Monthly budget", f"{over} over budget", f"{len(budgets) - over} of {len(budgets)} budgets kept")
else:
    budget_card = ("budget", "Monthly budget", "On track", f"{len(budgets)} of {len(budgets)} budgets kept")

rate = "" if flow["savings_rate"] is None else f"{percent(flow['savings_rate'])} of income"
invested = f", {rupees(flow['invested'], paise=False)} of it invested" if flow["invested"] else ""
cards([
    ("income", "Monthly income", rupees(flow["income"]), "Change it in Settings"),
    ("spent", "Total spent", rupees(flow["spent"]), "Without investments"),
    ("left", "Left over", rupees(flow["left"]), "Spent more than earned" if flow["left"] < 0 else rate + invested),
    budget_card,
])

plan = compare_routes(data)
if plan:
    with st.container(border=True):
        st.markdown("**Your best route**")
        st.write(best_route_in_short(plan))
        st.page_link("ui/pages/plan.py", label="See the full plan", icon=":material/arrow_forward:")

chart, side = st.columns([3, 2], gap="large")
with chart:
    st.subheader("Where the money went")
    table = calculate_total_categorical_expense(data.month(month))
    if table.empty:
        st.write(f"No spending in {month_name(month)}.")
    else:
        charts.spending_by_type(table)
with side:
    st.subheader("What stands out")
    insights = find_insights(data, month)[:4]
    if insights:
        insight_list(insights)
    else:
        st.write("Nothing unusual this month.")
    st.page_link("ui/pages/insights.py", label="See all insights", icon=":material/arrow_forward:")

if budgets:
    st.subheader("Budgets")
    left, right = st.columns(2, gap="large")
    for number, row in enumerate(budgets):
        text = f"{rupees(row['spent'], False)} of {rupees(row['limit'], False)}"
        if row["over"]:
            text += f", {rupees(-row['remaining'], False)} over"
        with (left, right)[number % 2]:
            meter(row["type"], text, row["used_percent"], row["over"])

st.subheader("Spending each month")
charts.spending_by_month(data.months, data.monthly["spent"].tolist(), "Spent", income=data.income)
