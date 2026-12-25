import streamlit as st

from finance.expense_calculator import month_name
from finance.health import health_score
from finance.insights import find_insights, spending_changes, unusual_payments
from finance.money_data import load_money_data
from finance.planning import project_savings
from ui import charts
from ui.common import month_picker, month_warning, page_title
from ui.style import cards, insight_list, meter
from utils.money_utils import rupees

data = load_money_data()
page_title("Insights", "Find patterns, reduce waste and look ahead.")
if data.transactions.empty:
    st.info("There are no entries yet. Add your first one on the Add Expense page.")
    st.stop()

one_month, over_time, ahead, health = st.tabs(["One month", "Over time", "Looking ahead", "Health score"])

with one_month:
    picker, _ = st.columns([1, 3])
    with picker:
        month = month_picker(data)
    month_warning(data, month)
    left, right = st.columns(2, gap="large")
    with left:
        st.subheader("What stands out")
        insights = find_insights(data, month)
        if insights:
            insight_list(insights)
        else:
            st.write("Nothing unusual this month.")
        if st.button("Ask the AI to explain this month", icon=":material/auto_awesome:"):
            st.session_state["pending_question"] = f"What stands out in {month_name(month)}, and what could I change?"
            st.switch_page("ui/pages/assistant.py")
    with right:
        st.subheader("Compared with a usual month")
        changes = spending_changes(data, month) if month in set(data.full_months["month"]) else []
        if changes:
            charts.change_from_usual(changes)
            st.caption("A usual month is the middle value of your other full months.")
        else:
            st.write("This needs a complete month, and at least one other to compare it with.")

with over_time:
    picker, _ = st.columns([1, 2])
    kind = picker.selectbox("Type", ["All spending", *data.types])
    if kind == "All spending":
        amounts = data.monthly["spent"].tolist()
    else:
        rows = data.transactions[data.transactions["Type"] == kind]
        amounts = rows.groupby(rows["Date"].dt.strftime("%Y-%m"))["Amount"].sum()
        amounts = amounts.reindex(data.months, fill_value=0).tolist()
    charts.spending_by_month(data.months, amounts, kind, key="over_time")

    st.subheader("Unusual payments")
    st.caption("Payments far above what is normal for their type.")
    unusual = unusual_payments(data)
    if unusual.empty:
        st.write("None found.")
    else:
        st.dataframe(
            unusual.assign(Date=unusual["Date"].dt.strftime("%d %b %Y"), Amount=unusual["Amount"].map(rupees),
                           Usual=unusual["Usual"].map(rupees))[["Date", "Type", "Amount", "Usual"]]
            .rename(columns={"Usual": "Typical payment"}),
            hide_index=True, width="stretch",
        )

with ahead:
    if data.full_months.empty:
        st.write("One full month of entries is needed for a projection.")
    else:
        months = st.slider("Months ahead", 3, 36, 12)
        table = project_savings(data, months)
        end = table.iloc[-1]
        no_savings = data.savings is None
        words = "could change by" if no_savings else "could be"
        st.markdown(f"By {month_name(end['month'])}, your savings {words} **{rupees(end['average'], False)}** "
                    "if every month is like your average month so far.")
        charts.savings_projection(table, no_savings)
        count = len(data.full_months)
        st.caption(
            f"Based on {count} full month{'' if count == 1 else 's'}. It includes money you invest, with no returns. "
            "The shaded area runs from every month being like your worst to every month being like your best."
            + (" Enter your savings in Settings to start from the real amount." if no_savings else "")
        )

with health:
    result = health_score(data)
    score = "–" if result["score"] is None else f"{result['score']} / 100"
    cards([("left", "Financial health score", score,
            f"{result['label']}, based on {result['parts_known']} of {len(result['parts'])} parts")])
    for part in result["parts"]:
        known = part["points"] is not None
        meter(part["part"], f"{part['points']:g} of {part['out_of']} points" if known else "Not counted",
              part["points"] / part["out_of"] * 100 if known else 0)
        st.caption(part["why"])
    st.caption("This is Rupee Guardian's own simple formula, not an official or credit score.")
