from datetime import date, timedelta

import streamlit as st

from finance.money_data import load_money_data
from finance.planning import saved_goal_plans
from ui.common import form_key, page_title, saved
from ui.style import meter
from utils.money_utils import rupees
from utils.settings_store import save_settings

STATUS = {
    "reached": ("success", "You have reached this goal."),
    "on track": ("success", "Realistic: this fits in what is left over after investing in a normal month."),
    "only by investing less": ("warning", "Only possible if you put less into investments."),
    "needs more than is left over": ("error", "This needs more than is left over in a normal month."),
    "date passed": ("warning", "The date has passed. Pick a new one."),
    "unknown": ("info", "One full month of entries is needed to say if this is realistic."),
}

data = load_money_data()
page_title("Goals", "Plan for a car, a house, a wedding or anything else.")

with st.expander("Add a goal", expanded=not data.goals, icon=":material/add:"):
    with st.form("new_goal", border=False):
        left, right = st.columns(2)
        name = left.text_input("Goal", placeholder="e.g. Goa trip", max_chars=60, key=form_key("goal", "name"))
        target = right.number_input("Target amount (₹)", min_value=0.0, step=1000.0, value=None, placeholder="Enter amount",
                                    key=form_key("goal", "target"))
        already = left.number_input("Saved so far (₹)", min_value=0.0, step=1000.0, value=0.0, key=form_key("goal", "saved"))
        by = right.date_input("Reach it by", value=date.today() + timedelta(days=365),
                              min_value=date.today() + timedelta(days=1), max_value=date(2100, 1, 1), format="DD/MM/YYYY",
                              key=form_key("goal", "date"))
        if st.form_submit_button("Save goal", type="primary"):
            if not name.strip() or not target:
                st.error("Enter a name and a target amount.")
            elif name.strip().lower() in [goal["name"].lower() for goal in data.goals]:
                st.error("You already have a goal with this name.")
            else:
                goal = {"name": name.strip(), "target": target, "saved": already, "date": by.isoformat()}
                save_settings(goals=[*data.goals, goal])
                saved(f"Saved the goal {name.strip()}.", empty_form="goal")

plans = saved_goal_plans(data)
if not plans:
    st.write("You have no goals yet.")
    st.stop()

spare = data.average("left_after_investing")
needed = sum(plan["needed_each_month"] for plan in plans if plan["months_left"])
if spare is not None:
    text = (f"All your goals together need **{rupees(needed)}** a month. "
            f"In a normal month you have **{rupees(spare)}** left after investing.")
    (st.success if needed <= spare else st.warning)(text)

for number, plan in enumerate(plans):
    with st.container(border=True):
        st.subheader(plan["name"])
        meter(f"{rupees(plan['saved'])} of {rupees(plan['target'])}", f"{plan['progress_percent']:g}%",
              plan["progress_percent"])
        if plan["remaining"] and plan["months_left"]:
            words = "month" if plan["months_left"] == 1 else "months"
            st.write(f"Save **{rupees(plan['needed_each_month'])}** a month for {plan['months_left']} {words}, "
                     f"until {date.fromisoformat(plan['date']):%d %B %Y}.")
        kind, message = STATUS[plan["status"]]
        getattr(st, kind)(message)

        goals = [dict(goal) for goal in data.goals]
        with st.popover("Change or delete"):
            new_saved = st.number_input("Saved so far (₹)", min_value=0.0, step=1000.0, value=float(plan["saved"]),
                                        key=f"saved_{plan['name']}")
            new_target = st.number_input("Target amount (₹)", min_value=1.0, step=1000.0, value=float(plan["target"]),
                                         key=f"target_{plan['name']}")
            new_date = st.date_input("Reach it by", value=date.fromisoformat(plan["date"]), format="DD/MM/YYYY",
                                     max_value=date(2100, 1, 1), key=f"date_{plan['name']}")
            if st.button("Save changes", type="primary", key=f"change_{plan['name']}"):
                goals[number].update(saved=new_saved, target=new_target, date=new_date.isoformat())
                save_settings(goals=goals)
                saved(f"Updated {plan['name']}.")
            if st.button("Delete goal", icon=":material/delete:", key=f"delete_{plan['name']}"):
                del goals[number]
                save_settings(goals=goals)
                saved(f"Deleted {plan['name']}.")
