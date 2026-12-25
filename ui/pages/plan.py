import streamlit as st

from finance.expense_calculator import spending
from finance.money_data import load_money_data
from finance.planning import RESERVE_MONTHS
from finance.routes import (
    EMERGENCY_WITHIN, began_later_note, best_route_in_short, compare_routes, join_names, next_steps, when,
)
from finance.saving_options import EXAMPLE_RETURNS, grow, options_for, time_frame
from ui.common import page_title, saved
from ui.style import cards, option_cards, route_cards
from utils.money_utils import percent, rupees
from utils.settings_store import save_settings

data = load_money_data()
page_title("My Plan", "The best way to budget, save and invest, worked out from your own figures.")
plan = compare_routes(data)
if plan is None:
    st.info("This needs one full month of entries. Add your expenses on the Add Expense page.")
    st.stop()

best = plan["best"]
(st.success if best["does_everything"] else st.warning)(best_route_in_short(plan))
if plan["date_passed"]:
    st.info(f"The date has passed for {join_names(plan['date_passed'])}, so it isn't in this plan. "
            "You can choose a new date on the Goals page.")

st.subheader("Three routes")
route_cards([
    {
        "name": route["name"],
        "badge": ("Best for you" if best["does_everything"] else "Closest") if route is best else "",
        "cut": f"{route['cut_percent']}% less on flexible types" if route["cut_percent"] else "No change in spending",
        "free": rupees(route["free"], paise=False),
        "lines": [
            f"Spending: {rupees(route['spent'], paise=False)} a month",
            f"Emergency savings full: {when(plan, route['emergency_done'])}",
            f"Goals on time: {route['goals_on_time']} of {len(route['goals'])}" if route["goals"] else "No goals set yet",
        ],
    }
    for route in plan["routes"]
])

if plan["began_later"]:
    st.caption(f"{began_later_note(plan)} That leaves less to spare than the average on the Goals page.")

st.subheader("What to do first")
st.markdown("\n".join(f"{number}. {step}" for number, step in enumerate(next_steps(plan), 1)))

with st.expander("Change what this plan assumes"), st.form("assumptions", border=False):
    types = sorted(spending(data.transactions)["Type"].unique())
    flexible = st.multiselect("Types you could cut back on", types, default=plan["flexible"],
                              help="Only these are reduced. Everything else stays at your average.")
    average_invested = data.average("invested")
    keep_investing = data.settings["keep_investing"]
    if average_invested:
        keep_investing = st.checkbox(f"Keep investing {rupees(average_invested, paise=False)} a month",
                                     value=keep_investing)
    if st.form_submit_button("Update the plan", type="primary"):
        same_types = sorted(flexible) == plan["flexible"]
        save_settings(flexible_types=data.settings["flexible_types"] if same_types else flexible,
                      keep_investing=keep_investing)
        saved("Plan updated.")

names = [route["name"] for route in plan["routes"]]
chosen = st.segmented_control("Show the details of", names, default=best["name"]) or best["name"]
route = plan["routes"][names.index(chosen)]
budget_tab, save_tab, invest_tab = st.tabs(["1. Budget", "2. Save", "3. Invest"])

with budget_tab:
    st.dataframe(
        [{
            "Type": row["type"],
            "Average month": rupees(row["average"], paise=False),
            "In this plan": rupees(row["suggested"], paise=False),
            "Change": rupees(row["suggested"] - row["average"], paise=False) if row["suggested"] < row["average"] else "Same",
        } for row in route["budget"]],
        hide_index=True, width="stretch",
    )
    if route["cut_amount"]:
        st.write(f"This saves **{rupees(route['cut_amount'], paise=False)}** a month compared with your average month.")
    irregular = [row for row in route["budget"] if not row["regular"]]
    if irregular:
        one = len(irregular) == 1
        st.caption(f"{join_names([row['type'] for row in irregular])} {'does' if one else 'do'}n't come up every month. "
                   f"{'Its amount is' if one else 'Their amounts are'} what to put aside each month, not a monthly limit.")
    if route["share_kept"] is not None:
        st.caption(f"You would keep {percent(route['share_kept'])} of your income, including what you invest. "
                   "A common guide is 20%.")
    limits = {row["type"]: float(round(row["suggested"])) for row in route["budget"] if row["regular"]}
    limits = {name: limit for name, limit in limits.items() if limit}
    replaces = [name for name in limits if name in data.budgets and data.budgets[name] != limits[name]]
    if replaces:
        st.caption(f"The button replaces your current budget for {join_names(replaces)}.")
    if limits and st.button("Use these as my budgets", type="primary"):
        save_settings(budgets={**data.budgets, **limits})
        saved("Budgets saved. The Dashboard now shows how you are doing.")

with save_tab:
    if route["free"] <= 0:
        st.write(f"On this route you are {rupees(-route['free'])} a month short, so nothing is left to save.")
    else:
        st.write(f"How to divide the **{rupees(route['free'])}** that is free each month, starting next month:")
        split = []
        if route["emergency_done"] != 0:
            split.append(("left", "Emergency savings", rupees(route["to_emergency"]),
                          f"Full: {when(plan, route['emergency_done'])}"))
        for goal in route["goals"]:
            note = "On time" if goal["on_time"] else "Late"
            done = f"{note}, ready {when(plan, goal['done'])}" if goal["done"] else "Not within 50 years"
            split.append(("budget", goal["name"], rupees(goal["each_month"]), done))
        if route["to_long_term"]:
            split.append(("income", "Long-term investing", rupees(route["to_long_term"]), "Emergency savings and goals are covered"))
        cards(split)
        waiting = [goal["name"] for goal in route["goals"] if not goal["each_month"]]
        if waiting:
            st.caption(f"{join_names(waiting)} starts when the goal before it is finished. Goals are filled one at a time, "
                       "earliest date first.")
    late = [goal["name"] for goal in route["goals"] if not goal["on_time"]]
    if late:
        st.warning(f"{join_names(late)} won't be ready on time on this route. A later date or a smaller target "
                   "on the Goals page would help.")
    if not route["goals"]:
        st.page_link("ui/pages/goals.py", label="Add a goal to include it in the plan", icon=":material/target:")
    st.caption(f"Emergency savings here means {RESERVE_MONTHS} months of your average spending, "
               f"{rupees(plan['emergency_target'], paise=False)}. "
               + (f"You have {rupees(plan['emergency_have'], paise=False)} of it, after leaving out what is saved for goals."
                  if plan["savings_known"] else "Your savings aren't entered in Settings, so this starts from ₹0."))

with invest_tab:
    st.write("What suits your money depends on when you need it. These are the common kinds of places for each part of your plan.")
    frames = {}
    if route["emergency_done"] != 0:
        frames["any day"] = ["emergency savings"]
    for goal in route["goals"]:
        frames.setdefault(time_frame(goal["months"]), []).append(goal["name"])
    frames.setdefault("long", []).append("long-term investing")
    for frame in ("any day", "short", "medium", "long"):
        if frame in frames:
            found = options_for(data, frame)
            st.markdown(f"**{found['title']}**")
            st.caption(f"For {join_names(frames[frame])}. {found['why']}")
            option_cards(found["options"])

    st.subheader("What could regular investing add up to?")
    left, right = st.columns(2)
    amount = left.number_input("Each month (₹)", min_value=100.0, step=500.0,
                               value=max(float(round(plan["invested"] + route["to_long_term"])), 1000.0))
    years = right.slider("Years", 1, 30, 10)
    cards([("budget", "You put in", rupees(amount * 12 * years, paise=False), f"{years * 12} months")] + [
        ("left", f"At {rate}% a year", rupees(grow(amount, years, rate), paise=False), "Example")
        for rate in EXAMPLE_RETURNS
    ])
    st.caption("These are examples and not forecasts. Real returns change every year and can be negative, and tax and fees "
               "are not included.")

st.divider()
if st.button("Ask the AI about this plan", icon=":material/auto_awesome:"):
    st.session_state["pending_question"] = "What is my best route to budget, save and invest, and what should I do first?"
    st.switch_page("ui/pages/assistant.py")
with st.expander("How the best route is chosen"):
    st.markdown(
        f"- The best route has the smallest cut that finishes every goal on time and fills your emergency savings "
        f"within {EMERGENCY_WITHIN} months. If no route does both, it is the one that gets closest.\n"
        "- Goals that can be finished on time get what they need first. Emergency savings get the rest, or half of the rest "
        "when there are also goals that will be late.\n"
        "- It assumes that every month is like your average full month, and it counts no interest or returns."
    )
st.caption("This is general information, not investment advice. It doesn't know your age, tax or how much risk suits you. "
           "Check the current rules, and talk to a SEBI-registered adviser before a big decision.")
