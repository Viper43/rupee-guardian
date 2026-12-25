import streamlit as st

from finance.expense_calculator import month_name


def page_title(title, subtitle):
    st.title(title)
    st.caption(subtitle)


def month_picker(data, label="Month"):
    """Choose a month, newest first. The choice is kept when you move between pages."""
    months = data.months[::-1] or [data.latest_month]
    chosen = st.session_state.get("chosen_month")
    index = months.index(chosen if chosen in months else data.latest_month)
    month = st.selectbox(label, months, index=index, format_func=month_name)
    st.session_state["chosen_month"] = month
    return month


def month_warning(data, month):
    """Say when a month's figures are not the whole story."""
    if data.months and month not in set(data.full_months["month"]):
        started = month <= data.today.strftime("%Y-%m")
        reason = "isn't over yet" if month == data.today.strftime("%Y-%m") else "is only partly recorded"
        reason = reason if started else "is in the future"
        st.info(f"{month_name(month)} {reason}, so its totals are incomplete and it isn't used in averages.")


def show_saved_message():
    """Show a message that was set just before the page reloaded."""
    message = st.session_state.pop("saved_message", None)
    if message:
        st.toast(message, icon=":material/check_circle:")


def form_key(form, field):
    """A name for an input box. It changes after each save, which empties the form."""
    return f"{form}_{field}_{st.session_state.get(f'{form}_version', 0)}"


def optional_amount(place, text, saved_value, key, **options):
    """A number box that can be emptied again.

    With a normal starting value, Streamlit puts the old number back when the box is emptied.
    """
    st.session_state.setdefault(key, saved_value)
    return place.number_input(text, min_value=0.0, value=None, key=key, **options)


def saved(message, empty_form=None):
    """Reload the page so every figure is up to date, then show the message."""
    if empty_form:
        st.session_state[f"{empty_form}_version"] = st.session_state.get(f"{empty_form}_version", 0) + 1
    st.session_state["saved_message"] = message
    st.rerun()

