import pandas as pd
import streamlit as st

from agents.llm_helper import get_llm
from finance.expense_calculator import is_saving
from finance.money_data import load_money_data
from ui.common import optional_amount, page_title, saved
from utils.money_utils import rupees
from utils.settings_store import save_settings

data = load_money_data()
page_title("Settings", "These figures are used on every page.")

with st.form("about_you"):
    st.subheader("About you")
    left, right = st.columns(2)
    name = left.text_input("Name (optional)", value=data.settings["name"], max_chars=40)
    income = right.number_input("Monthly income (₹)", min_value=0.0, step=1000.0, value=data.income)
    savings = optional_amount(left, "Current savings (₹, optional)", data.savings, "savings", step=1000.0,
                              placeholder="Not entered",
                              help="Money you could use today, such as your bank balance. Leave it empty if you'd rather not say.")
    st.caption("The same income is used for every month.")
    if st.form_submit_button("Save", type="primary"):
        changes = {"name": name.strip(), "current_savings": savings}
        if income != data.income:
            changes["monthly_income"] = income
        save_settings(**changes)
        saved("Settings saved.")

usual = data.usual_by_type()
types = [kind for kind in data.types if not is_saving(pd.Series([kind])).iloc[0]]
types += [kind for kind in data.budgets if kind not in types]
with st.form("budgets"):
    st.subheader("Monthly budgets")
    st.write("Enter a limit in rupees for each type you want to watch. Leave the others empty.")
    columns = st.columns(2)
    limits = {}
    for number, kind in enumerate(types):
        hint = f" (usually {rupees(usual[kind], paise=False)})" if usual.get(kind) else ""
        limits[kind] = optional_amount(columns[number % 2], f"{kind}{hint}", data.budgets.get(kind),
                                       f"budget_{kind}", step=500.0, placeholder="No budget")
    if usual:
        st.caption("The usual amount is the middle value of your full months.")
    if st.form_submit_button("Save budgets", type="primary"):
        save_settings(budgets={kind: limit for kind, limit in limits.items() if limit})
        saved("Budgets saved.")

st.subheader("AI")
llm = get_llm()
if llm:
    st.write(f"The AI key was found in .env. Model: {llm.model_name}, on Groq.")
else:
    st.write("No AI key found. Add rupee_Token to the .env file and restart the app.")
st.caption("Your settings, budgets and goals are saved in data/manual/my_settings.json on this computer.")
