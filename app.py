import streamlit as st

from ui.common import show_saved_message
from ui.style import CSS
from utils.csv_utils import PROJECT_DIR

st.set_page_config(page_title="Rupee Guardian", page_icon="🛡️", layout="wide")
st.html(CSS)

pages = [
    st.Page("ui/pages/dashboard.py", title="Dashboard", icon=":material/home:", default=True),
    st.Page("ui/pages/plan.py", title="My Plan", icon=":material/route:"),
    st.Page("ui/pages/add_expense.py", title="Add Expense", icon=":material/add_circle:"),
    st.Page("ui/pages/goals.py", title="Goals", icon=":material/target:"),
    st.Page("ui/pages/insights.py", title="Insights", icon=":material/bar_chart:"),
    st.Page("ui/pages/assistant.py", title="AI Assistant", icon=":material/auto_awesome:"),
    st.Page("ui/pages/settings.py", title="Settings", icon=":material/settings:"),
]
page = st.navigation(pages)
# The dark version shows on the light page when the sidebar is closed.
st.logo(PROJECT_DIR / "ui" / "logo.svg", size="large", icon_image=PROJECT_DIR / "ui" / "logo_dark.svg")
st.sidebar.caption("Track. Plan. Save. Grow.")
show_saved_message()
page.run()
