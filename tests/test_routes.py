from datetime import date

import pytest

from finance.routes import (
    average_by_type, began_later_note, best_route_in_short, compare_routes, flexible_types, next_steps, split_month, when,
)
from finance.saving_options import TIME_FRAMES, grow, options_for, time_frame
from utils import csv_utils
from utils.csv_utils import add_expenses
from utils.settings_store import save_settings

GOA = {"name": "Goa trip", "target": 30000, "saved": 0, "date": "2027-12-24"}       # 2,500 a month
CAR = {"name": "Car", "target": 600000, "saved": 50000, "date": "2029-12-24"}       # out of reach
SOON = {"name": "Phone", "target": 30000, "saved": 0, "date": "2027-06-24"}         # 5,000 a month


NOW_FREE = 2566.91  # the average of 3,692.14 after investing, less the insurance that began in September


def by_name(plan):
    return {route["name"]: route for route in plan["routes"]}


def test_a_new_regular_cost_counts_in_full(data):
    """Medical Insurance began in September, a month after the first full month."""
    rows = {row["type"]: row for row in average_by_type(data)}
    assert rows["Medical Insurance"]["average"] == 4500.92 and rows["Medical Insurance"]["began"] == "2026-09"
    assert rows["Trip"]["average"] == 6720.2 and rows["Trip"]["began"] is None  # once, so it is spread out
    plan = compare_routes(data)
    assert began_later_note(plan) == "Medical Insurance began in September 2026, so this plan counts its full monthly cost."
    assert by_name(plan)["As you are"]["free"] == NOW_FREE


def test_averages_match_the_other_pages(load):
    rows = load().transactions
    rows = rows[rows["Type"] != "Medical Insurance"]
    rows.assign(Date=rows["Date"].dt.strftime("%d-%m-%Y"))[["Date", "Type", "Amount"]].to_csv(
        csv_utils.TRANSACTIONS_FILE, index=False)
    data = load()
    plan = compare_routes(data)
    assert plan["began_later"] == [] and began_later_note(plan) == ""
    assert by_name(plan)["As you are"]["free"] == pytest.approx(data.average("left_after_investing"), abs=0.05)


def test_only_flexible_types_are_cut(data):
    assert flexible_types(data) == ["Family and shopping", "Lifestyle", "Misc", "Trip"]
    route = by_name(compare_routes(data))["Faster"]
    for row in route["budget"]:
        share = 0.75 if row["flexible"] else 1
        assert row["suggested"] == pytest.approx(row["average"] * share, abs=0.01)
    assert route["spent"] + route["free"] + 5000 == pytest.approx(90000, abs=0.01)


def test_you_can_choose_the_flexible_types(load):
    save_settings(flexible_types=["Transport", "No longer used"])
    assert flexible_types(load()) == ["Transport"]
    save_settings(flexible_types=[])
    plan = compare_routes(load())
    assert {route["cut_amount"] for route in plan["routes"]} == {0}
    assert plan["best"]["name"] == "As you are"


def test_the_smallest_cut_that_does_everything_is_best(load):
    assert compare_routes(load())["best"]["name"] == "Faster"           # emergency savings within two years
    save_settings(current_savings=150000)
    assert compare_routes(load())["best"]["name"] == "Balanced"
    save_settings(current_savings=400000)
    assert compare_routes(load())["best"]["name"] == "As you are"


def test_investing_can_be_paused(load):
    save_settings(keep_investing=False)
    plan = compare_routes(load())
    assert by_name(plan)["As you are"]["free"] == round(NOW_FREE + 5000, 2)
    assert "after investing" not in best_route_in_short(plan)


def test_goal_gets_what_it_needs_and_the_rest_is_for_emergencies(load):
    save_settings(goals=[GOA])
    route = by_name(compare_routes(load()))["As you are"]
    assert (route["goals"][0]["each_month"], route["to_emergency"]) == (2500, 66.91)
    assert route["goals"][0]["done"] == 12 and route["goals"][0]["on_time"]


def test_a_goal_out_of_reach_does_not_delay_the_others(load):
    save_settings(goals=[CAR, SOON])
    route = by_name(compare_routes(load()))["Balanced"]
    phone, car = route["goals"]
    assert phone["name"] == "Phone" and phone["on_time"]
    assert not car["on_time"] and car["done"] > car["months"]
    assert route["to_emergency"] > 0
    plan = compare_routes(load())
    assert not plan["best"]["does_everything"] and "Car would be late" in best_route_in_short(plan)


@pytest.mark.parametrize("money", [0, 1000, 5000, 7209.67, 100000])
@pytest.mark.parametrize("emergency", [0, 3000, 200000])
def test_every_rupee_goes_somewhere(money, emergency):
    goals = [{"name": "A", "remaining": 30000, "months": 6}, {"name": "B", "remaining": 550000, "months": 36}]
    to_emergency, to_goals, rest = split_month(money, emergency, goals)
    assert to_emergency + sum(to_goals.values()) + rest == pytest.approx(money)
    assert min(to_emergency, rest, *to_goals.values()) >= 0


def test_money_saved_for_a_goal_is_not_counted_twice(load):
    save_settings(current_savings=300000, goals=[{**CAR, "saved": 250000}])
    assert compare_routes(load())["emergency_have"] == 50000


def test_goal_with_a_past_date_is_named_and_left_out(load):
    save_settings(goals=[{**GOA, "date": "2026-01-01"}])
    plan = compare_routes(load())
    assert plan["date_passed"] == ["Goa trip"] and plan["best"]["goals"] == []


def test_spending_more_than_income(load):
    save_settings(monthly_income=60000)
    plan = compare_routes(load())
    assert plan["best"]["name"] == "Faster" and plan["best"]["to_emergency"] == 0
    assert best_route_in_short(plan).startswith("Every route spends more than you have")


def test_no_plan_without_a_full_month(load):
    assert compare_routes(load(date(2026, 8, 15))) is None


def test_dates_are_counted_from_today(data):
    plan = compare_routes(data)
    assert (when(plan, 1), when(plan, 0), when(plan, None)) == ("January 2027", "already full", "not within 50 years")


@pytest.mark.parametrize("months, frame", [(1, "short"), (35, "short"), (36, "medium"), (60, "medium"), (61, "long")])
def test_time_frames(months, frame):
    assert time_frame(months) == frame


def test_loan_payment_is_only_offered_with_a_loan(data):
    names = [option["option"] for option in options_for(data, "long")["options"]]
    assert "Extra payments into your loan" in names
    data.transactions = data.transactions[data.transactions["Type"] != "Home Loan EMI"]
    assert "Extra payments into your loan" not in [o["option"] for o in options_for(data, "long")["options"]]
    assert len(TIME_FRAMES["long"]["options"]) == 3


def test_growth():
    assert grow(1000, 10, 0) == 120000
    assert grow(1000, 1, 12) == pytest.approx(12646.5, abs=1)
    assert grow(5000, 10, 4) < grow(5000, 10, 7) < grow(5000, 10, 10)


def test_new_types_are_not_cut_until_chosen(load):
    save_settings(flexible_types=["Lifestyle"])
    add_expenses([{"Date": "2026-11-20", "Type": "Cinema", "Amount": 400}])
    assert flexible_types(load()) == ["Lifestyle"]


def test_first_steps_follow_the_best_route(load):
    save_settings(goals=[GOA])
    steps = next_steps(compare_routes(load()))
    assert steps[0] == "Limit Lifestyle to ₹14,745 a month, down from ₹19,660."
    assert "Put ₹2,500 a month towards Goa trip." in steps
    assert "Keep investing ₹5,000 a month." in steps
    assert "Trip to" not in " ".join(steps)  # a trip doesn't come up every month, so it has no monthly limit
    assert steps[-1].startswith("Enter your savings in Settings")


def test_first_steps_say_what_would_help(load):
    save_settings(goals=[GOA, {**CAR, "date": "2031-12-24"}])  # on time, but emergency savings take years
    steps = next_steps(compare_routes(load()))
    assert "When that goal is finished, use the same money for Car." in steps
    assert "Think about a later date for Car, so that your emergency savings fill up sooner." in steps
    save_settings(goals=[GOA, CAR])
    assert "Choose a later date or a smaller target for Car." in next_steps(compare_routes(load()))
