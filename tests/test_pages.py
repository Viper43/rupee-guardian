import json

import pytest
from streamlit.testing.v1 import AppTest

from utils import csv_utils, settings_store
from utils.csv_utils import get_data
from utils.settings_store import load_settings, save_settings

PAGES = ["dashboard", "plan", "add_expense", "goals", "insights", "assistant", "settings"]


def open_page(name):
    app = AppTest.from_file("../app.py", default_timeout=30).run()
    if name != "dashboard":
        app.switch_page(f"ui/pages/{name}.py").run()
    assert not app.exception
    return app


def button(app, label):
    return next(item for item in app.button if item.label == label)


@pytest.mark.parametrize("name", PAGES)
def test_page_opens(name):
    open_page(name)


@pytest.mark.parametrize("name", PAGES)
def test_page_opens_with_settings_filled_in(name):
    save_settings(name="<b>Asha</b>", current_savings=50000, budgets={"Lifestyle": 15000, "Transport": 9000}, goals=[
        {"name": "Goa", "target": 30000, "saved": 5000, "date": "2099-06-01"},
        {"name": "Old", "target": 30000, "saved": 5000, "date": "2020-06-01"},
    ])
    open_page(name)


@pytest.mark.parametrize("name", PAGES)
def test_page_opens_with_no_entries(name):
    csv_utils.TRANSACTIONS_FILE.unlink()
    open_page(name)


def test_adding_an_expense():
    app = open_page("add_expense")
    button(app, "Add expense").click().run()
    assert app.error[0].value == "Enter an amount above zero."

    next(item for item in app.number_input if item.label.startswith("Amount")).set_value(123.45)
    next(item for item in app.selectbox if item.label == "Expense type").set_value("Transport")
    button(app, "Add expense").click().run()
    assert not app.exception
    added = get_data().query("Id != ''")
    assert added[["Type", "Amount", "Payment Mode"]].values.tolist() == [["Transport", 123.45, "UPI"]]
    assert app.number_input[0].value is None


def test_adding_a_goal():
    app = open_page("goals")
    app.text_input[0].set_value("Goa trip")
    next(item for item in app.number_input if item.label.startswith("Target")).set_value(30000)
    button(app, "Save goal").click().run()
    assert not app.exception
    assert load_settings()["goals"][0]["name"] == "Goa trip"
    assert "Goa trip" in [item.value for item in app.subheader]


def test_saving_settings_keeps_income_tied_to_the_salary_file():
    app = open_page("settings")
    app.text_input[0].set_value("Asha")
    button(app, "Save").click().run()
    assert not app.exception
    stored = json.loads(settings_store.SETTINGS_FILE.read_text(encoding="utf-8"))
    assert stored == {"name": "Asha", "current_savings": None}


def test_saving_and_clearing_budgets():
    app = open_page("settings")
    app.number_input(key="budget_Lifestyle").set_value(15000)
    app.number_input(key="budget_Transport").set_value(9000)
    button(app, "Save budgets").click().run()
    assert load_settings()["budgets"] == {"Lifestyle": 15000, "Transport": 9000}
    app.number_input(key="budget_Lifestyle").set_value(None)
    button(app, "Save budgets").click().run()
    assert not app.exception
    assert load_settings()["budgets"] == {"Transport": 9000}


def test_savings_can_be_removed_again():
    save_settings(current_savings=50000)
    app = open_page("settings")
    assert app.number_input(key="savings").value == 50000
    app.number_input(key="savings").set_value(None)
    button(app, "Save").click().run()
    assert load_settings()["current_savings"] is None


def test_chat_without_a_key():
    app = open_page("assistant")
    app.chat_input[0].set_value("Can I buy a ₹40k watch?").run()
    assert not app.exception
    assert any("11 months" in item.value for item in app.markdown)
    assert len(app.session_state["messages"]) == 1
    # The example questions make way for the chat.
    assert [item.label for item in app.button] == ["Clear chat"]


def test_plan_can_become_the_budgets():
    save_settings(budgets={"Lifestyle": 99999, "Pets": 500})
    app = open_page("plan")
    button(app, "Use these as my budgets").click().run()
    assert not app.exception
    budgets = load_settings()["budgets"]
    assert budgets["Lifestyle"] == 14745 and budgets["Home Loan EMI"] == 22125
    assert budgets["Pets"] == 500      # other budgets stay
    assert "Trip" not in budgets       # it doesn't come up every month


def test_changing_what_the_plan_assumes():
    app = open_page("plan")
    app.multiselect[0].set_value(["Lifestyle"])
    app.checkbox[0].set_value(False)
    button(app, "Update the plan").click().run()
    assert not app.exception
    settings = load_settings()
    assert settings["flexible_types"] == ["Lifestyle"] and settings["keep_investing"] is False


def test_every_route_can_be_shown_with_a_late_goal():
    save_settings(goals=[{"name": "House", "target": 6000000, "saved": 0, "date": "2027-12-01"}])
    app = open_page("plan")
    for name in ("As you are", "Balanced", "Faster"):
        app.segmented_control[0].set_value(name).run()
        assert not app.exception
        assert any("House won't be ready on time" in item.value for item in app.warning)


def test_plan_when_spending_is_above_income():
    save_settings(monthly_income=60000)
    app = open_page("plan")
    assert app.warning[0].value.startswith("Every route spends more than you have")


def test_plan_can_be_sent_to_the_assistant():
    app = open_page("plan")
    button(app, "Ask the AI about this plan").click().run()
    assert not app.exception
    assert any("Faster is your best route" in item.value for item in app.markdown)
