from datetime import date

import pandas as pd
import pytest

from finance.expense_calculator import calculate_expense, calculate_total_categorical_expense, is_loan, is_saving
from finance.health import health_score
from finance.insights import find_insights, spending_changes, unusual_payments
from finance.planning import budget_status, can_afford, goal_plan, months_until, project_savings
from utils.csv_utils import add_expenses
from utils.settings_store import save_settings


@pytest.mark.parametrize("month, spent, left", [
    ("2026-08", 63796.41, 26203.59),
    ("2026-09", 101257.89, -11257.89),
    ("2026-10", 91506.38, -1506.38),
    ("2026-11", 68670.76, 21329.24),
])
def test_known_months(data, month, spent, left):
    flow = data.month_cashflow(month)
    assert (flow["spent"], flow["left"], flow["invested"]) == (spent, left, 5000)
    assert flow["left_after_investing"] == round(left - 5000, 2)


def test_types_are_recognised():
    types = pd.Series(["Investment", "Mutual Funds / SIP", "Home Loan EMI", "Gossip", "Medical Insurance"])
    assert is_saving(types).tolist() == [True, True, False, False, False]
    assert is_loan(types).tolist() == [False, False, True, False, False]


def test_spending_by_type_adds_up(data):
    rows = data.month("2026-09")
    table = calculate_total_categorical_expense(rows)
    assert table["Type"].iloc[0] == "Trip"
    assert "Investment" not in table["Type"].tolist()
    assert round(table["Amount"].sum(), 2) == calculate_expense(rows)["total_expense"]
    assert abs(table["Share"].sum() - 100) < 0.5


def test_only_complete_months_are_used_in_averages(data):
    assert data.full_months["month"].tolist() == ["2026-08", "2026-09", "2026-10", "2026-11"]
    assert data.average("left") == 8692.14
    assert data.average("left_after_investing") == 3692.14


def test_a_few_entries_do_not_make_a_month_complete(load):
    add_expenses([{"Date": "2026-12-20", "Type": "Transport", "Amount": 50}])
    assert "2026-12" not in load(date(2027, 1, 15)).full_months["month"].tolist()
    assert load().latest_month == "2026-12"


def test_payment_in_the_future_does_not_become_the_latest_month(load):
    add_expenses([{"Date": "2027-03-01", "Type": "Transport", "Amount": 50}])
    assert load().latest_month == "2026-11"


def test_budgets(load):
    save_settings(budgets={"Lifestyle": 15000, "Transport": 8000, "Trip": 1000})
    rows = {row["type"]: row for row in budget_status(load(), "2026-11")}
    assert rows["Lifestyle"]["over"] and rows["Lifestyle"]["remaining"] == -3613.80
    assert not rows["Transport"]["over"] and rows["Transport"]["used_percent"] == 90.2
    assert rows["Trip"]["spent"] == 0


@pytest.mark.parametrize("target, months", [
    (date(2026, 12, 24), 0), (date(2026, 12, 31), 1), (date(2027, 1, 1), 1), (date(2027, 12, 24), 12),
])
def test_months_until(target, months):
    assert months_until(target, date(2026, 12, 24)) == months


@pytest.mark.parametrize("target, saved, by, status", [
    (30000, 0, date(2027, 12, 24), "on track"),                       # 2,500 a month
    (60000, 0, date(2027, 12, 24), "only by investing less"),         # 5,000 a month
    (600000, 0, date(2027, 12, 24), "needs more than is left over"),  # 50,000 a month
    (30000, 30000, date(2027, 12, 24), "reached"),
    (30000, 0, date(2026, 1, 1), "date passed"),
])
def test_goal_status(data, target, saved, by, status):
    assert goal_plan(data, target, saved, by)["status"] == status


def test_purchase_without_savings_entered(data):
    result = can_afford(data, 40000)
    assert result["verdict"] == "not today, save up first"
    assert (result["months_to_save"], result["months_to_save_if_not_investing"]) == (11, 5)


@pytest.mark.parametrize("savings, verdict, still_to_save", [
    (400000, "yes, from savings", 0),
    (253923.58, "not today, save up first", 30000),  # 10,000 above the reserve of three months
    (100000, "not today, save up first", 40000),
])
def test_purchase_keeps_an_emergency_reserve(load, savings, verdict, still_to_save):
    save_settings(current_savings=savings)
    result = can_afford(load(), 40000)
    assert (result["verdict"], result["still_to_save"]) == (verdict, still_to_save)


def test_purchase_when_nothing_is_left_over(load):
    save_settings(monthly_income=50000)
    result = can_afford(load(), 40000)
    assert result["verdict"] == "no, nothing is normally left over"
    assert result["months_to_save"] is None


def test_projection(load):
    save_settings(current_savings=100000)
    table = project_savings(load(), 12)
    assert len(table) == 13 and table["average"].iloc[0] == 100000
    assert table["month"].iloc[-1] == "2027-12"
    assert table["average"].iloc[-1] == pytest.approx(100000 + 12 * 8692.14, abs=0.1)
    assert (table["worst"] <= table["average"]).all() and (table["average"] <= table["best"]).all()


def test_health_score_leaves_out_what_is_missing(data, load):
    result = health_score(data)
    assert (result["score"], result["parts_known"]) == (74, 2)
    save_settings(current_savings=0, budgets={"Lifestyle": 15000, "Transport": 8000})
    points = {part["part"]: part["points"] for part in health_score(load())["parts"]}
    assert points["Budgets kept"] == 12.5
    assert points["Emergency savings"] == 0


def test_insights(data):
    titles = [item["title"] for item in find_insights(data, "2026-10")]
    assert titles[0] == "You spent ₹1,506 more than you earned"
    assert "Lifestyle is up the most" in titles
    # July has three days of data, so nothing is compared with a usual month.
    assert not any("the most" in item["title"] for item in find_insights(data, "2026-07"))


def test_one_holiday_does_not_change_a_usual_month(data):
    trip = next(row for row in spending_changes(data, "2026-11") if row["type"] == "Trip")
    assert trip["usual"] == 0 and trip["change"] == 0


def test_regular_large_payments_are_not_unusual(data):
    found = unusual_payments(data)
    assert "Home Loan EMI" not in found["Type"].tolist()
    assert found.iloc[0]["Amount"] == 9260
