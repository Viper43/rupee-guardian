"""Compares three ways to budget and save, and picks the best one for this person's goals.

The best route is the one with the smallest cut in spending that finishes every goal on time
and fills the emergency savings within two years.
"""
from datetime import date

import pandas as pd

from finance.expense_calculator import month_name, spending
from finance.planning import RESERVE_MONTHS, months_until
from utils.money_utils import rupees

ROUTES = {"As you are": 0, "Balanced": 10, "Faster": 25}  # % less on the types that can be cut back
EMERGENCY_WITHIN = 24   # months
LONGEST = 600           # months: stop looking after 50 years
# Everything else counts as something you could cut back on, until you choose on the My Plan page.
MUST_HAVE_WORDS = (
    r"\b(?:emi|loans?|rent|insurance|medical|medicines?|health|school|education|fees?|tax(?:es)?|bills?|"
    r"utilit(?:y|ies)|household|grocer(?:y|ies)|transport|fuel|office)\b"
)


def average_by_type(data):
    """What each type costs in an average full month, largest first.

    An average is used here, and not the usual month, so that a yearly trip is saved for as well.
    A regular cost that began later, such as a new insurance, counts only from the month it began.
    """
    full = data.full_months["month"].tolist()
    rows = spending(data.transactions)
    rows = rows.assign(Month=rows["Date"].dt.strftime("%Y-%m"))
    rows = rows[rows["Month"].isin(full)]
    averages = []
    for name, payments in rows.groupby("Type"):
        paid_in = payments["Month"].nunique()
        since = full[full.index(payments["Month"].min()):]
        regular = paid_in * 2 > len(full)
        began_later = regular and paid_in == len(since) < len(full)
        averages.append({
            "type": name,
            "average": round(float(payments["Amount"].sum()) / len(since if began_later else full), 2),
            "regular": regular,
            "began": since[0] if began_later else None,
        })
    return sorted(averages, key=lambda row: row["average"], reverse=True)


def flexible_types(data):
    """The types that could be cut back: the ones chosen on the My Plan page, or a first guess from their names."""
    names = sorted(spending(data.transactions)["Type"].unique())
    chosen = data.settings["flexible_types"]
    if chosen is not None:
        return [name for name in names if name in chosen]
    must_have = pd.Series(names, dtype=str).str.contains(MUST_HAVE_WORDS, case=False, regex=True)
    return [name for name, needed in zip(names, must_have) if not needed]


def split_month(money, emergency, goals, month=1):
    """Divide one month's money between emergency savings and goals. What remains is for long-term investing.

    Goals that can be finished on time get what they need first. Emergency savings get the rest, or half of
    the rest when there are also goals that will be late. Goals are filled one by one, earliest date first.
    """
    money = max(money, 0)
    needed = total = 0.0
    some_late = False
    for goal in goals:
        total += goal["remaining"]
        rate = max(needed, total / max(goal["months"] - month + 1, 1))
        if rate > money + 0.01:
            some_late = True
            break
        needed = min(rate, money)
    to_emergency = min(max(emergency, 0), (money - needed) / (2 if some_late else 1))
    rest = money - to_emergency
    to_goals = {}
    for goal in goals:
        to_goals[goal["name"]] = min(goal["remaining"], rest)
        rest -= to_goals[goal["name"]]
    return to_emergency, to_goals, rest


def months_to_finish(money, emergency, goals):
    """When the emergency savings and each goal are full, in months from now. None means not within 50 years."""
    waiting = [dict(goal) for goal in goals]
    emergency_done = 0 if emergency <= 0 else None
    goals_done = {goal["name"]: None for goal in goals}
    for month in range(1, LONGEST + 1):
        if money <= 0 or (emergency_done is not None and not waiting):
            break
        to_emergency, to_goals, _ = split_month(money, emergency, waiting, month)
        emergency -= to_emergency
        if emergency_done is None and emergency <= 0.01:
            emergency, emergency_done = 0, month
        for goal in waiting:
            goal["remaining"] -= to_goals[goal["name"]]
            if goal["remaining"] <= 0.01:
                goals_done[goal["name"]] = month
        waiting = [goal for goal in waiting if goals_done[goal["name"]] is None]
    return emergency_done, goals_done


def compare_routes(data):
    """The three routes with their budgets, dates and monthly split, and which one is best. None without a full month."""
    if data.full_months.empty:
        return None
    averages = average_by_type(data)
    flexible = flexible_types(data)
    spent_now = sum(row["average"] for row in averages)
    invested = data.average("invested") if data.settings["keep_investing"] else 0.0

    goals, date_passed, already_saved = [], [], 0.0
    for goal in sorted(data.goals, key=lambda goal: goal["date"]):
        remaining = goal["target"] - goal["saved"]
        months = months_until(date.fromisoformat(goal["date"]), data.today)
        already_saved += goal["saved"]
        if remaining > 0 and months:
            goals.append({"name": goal["name"], "remaining": remaining, "months": months, "date": goal["date"]})
        elif remaining > 0:
            date_passed.append(goal["name"])

    # Money already put aside for goals can't be the emergency savings as well.
    emergency_target = round(data.average("spent") * RESERVE_MONTHS, 2)
    emergency_have = round(max((data.savings or 0) - already_saved, 0), 2)
    emergency_needed = max(emergency_target - emergency_have, 0)

    routes = []
    for name, cut in ROUTES.items():
        budget = [
            {**row, "flexible": row["type"] in flexible,
             "suggested": round(row["average"] * (1 - cut / 100), 2) if row["type"] in flexible else row["average"]}
            for row in averages
        ]
        spent = round(sum(row["suggested"] for row in budget), 2)
        free = round(data.income - spent - invested, 2)
        emergency_done, goals_done = months_to_finish(free, emergency_needed, goals)
        to_emergency, to_goals, to_long_term = split_month(free, emergency_needed, goals)
        results = [
            {**goal, "done": goals_done[goal["name"]], "each_month": round(to_goals[goal["name"]], 2),
             "on_time": goals_done[goal["name"]] is not None and goals_done[goal["name"]] <= goal["months"]}
            for goal in goals
        ]
        routes.append({
            "name": name,
            "cut_percent": cut,
            "budget": budget,
            "spent": spent,
            "cut_amount": round(spent_now - spent, 2),
            "free": free,
            "share_kept": round((data.income - spent) / data.income * 100, 1) if data.income > 0 else None,
            "emergency_done": emergency_done,
            "to_emergency": round(to_emergency, 2),
            "goals": results,
            "goals_on_time": sum(goal["on_time"] for goal in results),
            "to_long_term": round(to_long_term, 2),
            "does_everything": all(goal["on_time"] for goal in results)
                               and emergency_done is not None and emergency_done <= EMERGENCY_WITHIN,
        })

    def distance(route):
        done = route["emergency_done"]
        return -route["goals_on_time"], LONGEST + 1 if done is None else done, -route["free"]

    best = next((route for route in routes if route["does_everything"]), None) or min(routes, key=distance)
    return {
        "routes": routes,
        "best": best,
        "flexible": flexible,
        "invested": invested,
        "income": data.income,
        "emergency_target": emergency_target,
        "emergency_have": emergency_have,
        "savings_known": data.savings is not None,
        "date_passed": date_passed,
        "began_later": [(row["type"], row["began"]) for row in averages if row["began"]],
        "today": data.today,
    }


def when(plan, months):
    """Months from now as words, such as "August 2028"."""
    if months is None:
        return "not within 50 years"
    return "already full" if months == 0 else month_name(pd.Period(plan["today"], freq="M") + months)


def join_names(names):
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}" if names else ""


def began_later_note(plan):
    """Why the plan can have less to spare than the average on the other pages. Empty when there is no such type."""
    began = [f"{name} began in {month_name(month)}" for name, month in plan["began_later"]]
    return f"{join_names(began)}, so this plan counts {'its' if len(began) == 1 else 'their'} full monthly cost." if began else ""


def best_route_in_short(plan):
    """The conclusion in two or three sentences."""
    best = plan["best"]
    if best["free"] <= 0:
        return (f"Every route spends more than you have. Even with {best['cut_percent']}% less on flexible types, "
                f"you are {rupees(-best['free'])} a month short"
                + (" after investing." if plan["invested"] else "."))
    if best["does_everything"]:
        opening = f"{best['name']} is your best route."
    else:
        opening = f"No route does everything in time, and {best['name']} gets closest."
    if best["cut_amount"]:
        how = f"Spending {best['cut_percent']}% less on {join_names(plan['flexible'])} leaves"
    else:
        how = "Spending the way you do now leaves"
    after = " after investing" if plan["invested"] else ""
    middle = f" {how} {rupees(best['free'])} a month{after}."

    results = []
    if best["emergency_done"] == 0:
        results.append("Your emergency savings are already full")
    elif best["emergency_done"]:
        results.append(f"Your emergency savings are full by {when(plan, best['emergency_done'])}")
    else:
        results.append("Your emergency savings are not full within 50 years")
    late = [goal["name"] for goal in best["goals"] if not goal["on_time"]]
    if late:
        results.append(f"{join_names(late)} would be late")
    elif best["goals"]:
        results.append("every goal is on time")
    counted = "" if plan["savings_known"] else " Your savings aren't entered in Settings, so this starts from ₹0."
    return f"{opening}{middle} {', and '.join(results)}.{counted}"


def next_steps(plan):
    """What to do first on the best route, in order."""
    best = plan["best"]
    cuts = [row for row in best["budget"] if row["suggested"] < row["average"] and row["regular"]][:2]
    steps = [f"Limit {row['type']} to {rupees(row['suggested'], paise=False)} a month, down from "
             f"{rupees(row['average'], paise=False)}." for row in cuts]
    if best["free"] <= 0:
        return steps + ["Look for a cost to lower among the types that stay the same, or for a way to earn more."]
    if best["to_emergency"]:
        steps.append(f"Put {rupees(best['to_emergency'], paise=False)} a month into emergency savings, "
                     f"until you have {rupees(plan['emergency_target'], paise=False)}.")
    steps += [f"Put {rupees(goal['each_month'], paise=False)} a month towards {goal['name']}."
              for goal in best["goals"] if goal["each_month"]]
    waiting = [goal["name"] for goal in best["goals"] if not goal["each_month"]]
    if waiting:
        steps.append(f"When that goal is finished, use the same money for {join_names(waiting)}.")
    if plan["invested"]:
        steps.append(f"Keep investing {rupees(plan['invested'], paise=False)} a month.")
    if best["to_long_term"]:
        steps.append(f"Put {rupees(best['to_long_term'], paise=False)} a month into long-term investing.")
    late = [goal["name"] for goal in best["goals"] if not goal["on_time"]]
    if late:
        steps.append(f"Choose a later date or a smaller target for {join_names(late)}.")
    elif best["goals"] and not best["does_everything"]:
        largest = max(best["goals"], key=lambda goal: goal["remaining"])["name"]
        steps.append(f"Think about a later date for {largest}, so that your emergency savings fill up sooner.")
    if not plan["savings_known"]:
        steps.append("Enter your savings in Settings, so that the plan doesn't start from ₹0.")
    return steps
