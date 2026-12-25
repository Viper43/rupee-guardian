"""The calculations the AI can ask for. Python does all the arithmetic.

Every result is ready to read (₹1,01,257.89, not 101257.89), so the AI only has to copy figures.
"in_short" is the conclusion, written here so that the AI doesn't have to draw its own.
"""
from datetime import date

from langchain_core.tools import StructuredTool

from finance.expense_calculator import calculate_total_categorical_expense, month_name, spending
from finance.health import health_score
from finance.insights import MIN_CHANGE, find_insights, spending_changes
from finance.planning import budget_status, can_afford, goal_plan, project_savings, saved_goal_plans
from finance.routes import began_later_note, best_route_in_short, compare_routes, next_steps, when
from finance.saving_options import options_for, time_frame
from utils.money_utils import percent, rupees

NOT_ENTERED = "not entered in Settings"


def _money(value, missing="unknown, no full month of entries yet"):
    return missing if value is None else rupees(value)


def _left(value):
    return f"{rupees(value)} (spent more than earned)" if value < 0 else rupees(value)


def _months(count):
    if count is None:
        return "not possible, nothing is normally left over"
    return "none" if count == 0 else f"{count} month{'' if count == 1 else 's'}"


def build_tools(data):
    """Tools tied to one person's data, by name."""

    def pick_month(month):
        month = (month or "").strip() or data.latest_month
        if month not in data.months:
            raise ValueError(f"No entries for {month}. Months with entries: {', '.join(data.months)}")
        return month

    def pick_type(name):
        for known in data.types:
            if known.lower() == name.strip().lower():
                return known
        raise ValueError(f"No type called {name}. Types: {', '.join(data.types)}")

    def flow_text(month):
        flow = data.month_cashflow(month)
        return {
            "month": month_name(month),
            "complete_month": month in set(data.full_months["month"]),
            "income": rupees(flow["income"]),
            "spent": rupees(flow["spent"]),
            "left_over": _left(flow["left"]),
            "invested_from_left_over": rupees(flow["invested"]),
            "share_of_income_left": "unknown" if flow["savings_rate"] is None else percent(flow["savings_rate"]),
        }

    def month_in_short(month):
        flow = data.month_cashflow(month)
        if flow["left"] < 0:
            result = f"{rupees(-flow['left'])} more than your income of {rupees(flow['income'])}"
        else:
            result = f"which left {rupees(flow['left'])} of your income of {rupees(flow['income'])}"
        invested = f" You also invested {rupees(flow['invested'])}." if flow["invested"] else ""
        return f"In {month_name(month)} you spent {rupees(flow['spent'])}, {result}.{invested}"

    def reasons(month):
        """The types that were furthest above a usual month."""
        higher = [row for row in spending_changes(data, month) if row["change"] >= MIN_CHANGE][:3]
        return [f"{row['type']}: {rupees(row['spent'])}, {rupees(row['change'])} more than in a usual month"
                for row in higher]

    def spending_summary(month: str = "") -> dict:
        """One month only (YYYY-MM): income, spending, money left over and spending by type. Empty = latest month."""
        month = pick_month(month)
        table = calculate_total_categorical_expense(data.month(month))
        top = f" Most went to {table['Type'].iloc[0]}, {rupees(table['Amount'].iloc[0])}." if len(table) else ""
        return {"in_short": month_in_short(month) + top, **flow_text(month), "spending_by_type": [
            {"type": row.Type, "amount": rupees(row.Amount), "share": percent(row.Share), "payments": row.Payments}
            for row in table.itertuples()
        ]}

    def compare_months(first_month: str, second_month: str) -> dict:
        """Compare two months (YYYY-MM): totals, and how much each type changed from the first to the second."""
        first, second = pick_month(first_month), pick_month(second_month)
        amounts = [
            calculate_total_categorical_expense(data.month(month)).set_index("Type")["Amount"]
            for month in (first, second)
        ]
        before, after = amounts[0].align(amounts[1], fill_value=0)
        change = (after - before).sort_values(key=abs, ascending=False)
        total = data.month_cashflow(second)["spent"] - data.month_cashflow(first)["spent"]
        biggest = f" The biggest change was {change.index[0]}: {_change(change.iloc[0])}." if len(change) else ""
        return {
            "in_short": f"Spending in {month_name(second)} compared with {month_name(first)}: {_change(total)}.{biggest}",
            "first": flow_text(first),
            "second": flow_text(second),
            "change_in_spending": _change(total),
            "change_by_type": [
                {"type": name, "first": rupees(before[name]), "second": rupees(after[name]), "change": _change(value)}
                for name, value in change.items()
            ],
        }

    def spending_history(type: str = "") -> dict:
        """Every month side by side, with the average, the highest and lowest month and the reasons.
        Use this for the best, worst, highest or lowest month and for trends. Empty type = all spending."""
        rows = data.transactions if not type else data.transactions[data.transactions["Type"] == pick_type(type)]
        by_month = rows if type else spending(rows)
        by_month = by_month.groupby(by_month["Date"].dt.strftime("%Y-%m"))["Amount"].sum()
        by_month = by_month.reindex(data.months, fill_value=0)
        full = by_month[by_month.index.isin(data.full_months["month"])]
        name = pick_type(type) if type else "all spending"
        in_short, why = f"{rupees(by_month.sum())} in total for {name}.", []
        if len(full) > 1:
            highest, lowest = full.idxmax(), full.idxmin()
            in_short = (f"Of the complete months, {month_name(highest)} was the highest for {name}, {rupees(full.max())}, "
                        f"and {month_name(lowest)} the lowest, {rupees(full.min())}.")
            why = [] if type else reasons(highest)
        return {
            "in_short": in_short,
            "type": name,
            **({"why_the_highest_month_was_high": why} if why else {}),
            "months": [
                {"month": month_name(month), "amount": rupees(amount), "complete_month": month in full.index}
                for month, amount in by_month.items()
            ],
            "total": rupees(by_month.sum()),
            "average_of_complete_months": _money(full.mean() if len(full) else None),
        }

    def largest_payments(month: str = "", type: str = "", count: int = 5) -> dict:
        """The largest single payments. Month is YYYY-MM, or "all" for every month. Type is optional."""
        everything = month.strip().lower() == "all"
        rows = spending(data.transactions if everything else data.month(pick_month(month)))
        if type:
            rows = data.transactions if everything else data.month(pick_month(month))
            rows = rows[rows["Type"] == pick_type(type)]
        rows = rows.nlargest(max(1, min(count, 10)), "Amount")
        return {
            "period": "all months" if everything else month_name(pick_month(month)),
            "payments": [
                {"date": f"{row.Date:%d %B %Y}", "type": row.Type, "amount": rupees(row.Amount)}
                for row in rows.itertuples()
            ],
        }

    def budget_check(month: str = "") -> dict:
        """How each budget is doing in one month (YYYY-MM). Empty = latest month."""
        month = pick_month(month)
        if not data.budgets:
            return {"month": month_name(month), "budgets": "none set. They can be added in Settings."}
        rows = budget_status(data, month)
        over = [f"{row['type']} by {rupees(-row['remaining'])}" for row in rows if row["over"]]
        in_short = f"In {month_name(month)} you " + (
            f"went over {len(over)} of {len(rows)} budgets: {', '.join(over)}." if over
            else f"kept all your budgets ({len(rows)} of {len(rows)}).")
        return {"in_short": in_short, "month": month_name(month), "budgets": [
            {"type": row["type"], "budget": rupees(row["limit"]), "spent": rupees(row["spent"]),
             "used": percent(row["used_percent"]),
             "result": f"{rupees(-row['remaining'])} over" if row["over"] else f"{rupees(row['remaining'])} left"}
            for row in rows
        ]}

    def purchase_in_short(result):
        verdict, price = result["verdict"], rupees(result["price"])
        if verdict == "yes, from savings":
            return f"Yes. You can pay {price} from your savings and still keep three months of spending aside."
        if verdict == "yes, from one normal month":
            return f"Yes. {price} fits in what is left over in one normal month."
        if verdict == "unknown":
            return "That can't be said yet, because there is no full month of entries."
        if verdict == "no, nothing is normally left over":
            return "No. In a normal month nothing is left over to save up with."
        spare, paused = result["months_to_save"], result["months_to_save_if_not_investing"]
        if spare is None:
            wait = f"Saving up takes {_months(paused)}, and only if you pause investing"
        else:
            wait = f"Saving up takes {_months(spare)}, or {_months(paused)} if you pause investing"
        if result["savings"] is None:
            return (f"Not from one month's money. {wait}. Your savings aren't entered in Settings, "
                    "so they are not counted.")
        return (f"Not yet, if you want to keep three months of spending aside. "
                f"You still need {rupees(result['still_to_save'])}. {wait}.")

    def purchase_check(price: float) -> dict:
        """Whether something can be bought now, and how long saving up for it would take. Price is in rupees."""
        if price <= 0:
            raise ValueError("The price must be above zero.")
        result = can_afford(data, price)
        return {
            "in_short": purchase_in_short(result),
            "price": rupees(price),
            "savings": _money(result["savings"], NOT_ENTERED),
            "emergency_reserve_to_keep": _money(result["reserve_to_keep"]) + " (three months of normal spending)",
            "savings_free_to_use": _money(result["savings_usable"], "unknown, savings are " + NOT_ENTERED),
            "still_to_save": rupees(result["still_to_save"]),
            "spare_in_a_normal_month_after_investing": _money(result["spare_each_month"]),
            "time_to_save_up": _months(result["months_to_save"]),
            "spare_in_a_normal_month_if_investing_is_paused": _money(result["left_each_month_before_investing"]),
            "time_to_save_up_if_investing_is_paused": _months(result["months_to_save_if_not_investing"]),
        }

    def goal_in_short(plan):
        needed = f"it needs {rupees(plan['needed_each_month'])} a month"
        spare = _money(plan["spare_each_month"])
        return {
            "reached": "Reached: the full amount is saved.",
            "date passed": f"The date has passed with {rupees(plan['remaining'])} still to save.",
            "unknown": f"Not clear yet: {needed}, but there is no full month of entries to compare with.",
            "on track": f"Yes, realistic: {needed}, and {spare} is left after investing in a normal month.",
            "only by investing less": f"Only if you invest less: {needed}, but {spare} is left after investing "
                                      "in a normal month.",
            "needs more than is left over": f"Not at the moment: {needed}, which is more than is left over "
                                            "in a normal month, even without investing.",
        }[plan["status"]]

    def goal_text(name, plan):
        return {
            "goal": name,
            "in_short": goal_in_short(plan),
            "target": rupees(plan["target"]),
            "saved": rupees(plan["saved"]),
            "still_to_save": rupees(plan["remaining"]),
            "progress": percent(plan["progress_percent"]),
            "time_until_the_goal_date": _months(plan["months_left"]),
            "needed_each_month": rupees(plan["needed_each_month"]),
            "spare_in_a_normal_month_after_investing": _money(plan["spare_each_month"]),
            "spare_in_a_normal_month_if_investing_is_paused": _money(plan["left_each_month_before_investing"]),
        }

    def goals_check() -> dict:
        """Progress of the goals saved in the app, and the monthly saving each one needs."""
        plans = saved_goal_plans(data)
        if not plans:
            return {"goals": "none saved. They can be added on the Goals page."}
        return {
            "goals": [goal_text(plan["name"], plan) for plan in plans],
            "needed_each_month_for_all_goals": rupees(sum(plan["needed_each_month"] for plan in plans)),
        }

    def plan_new_goal(target_amount: float, target_date: str, already_saved: float = 0) -> dict:
        """Monthly saving needed to reach an amount in rupees by a date (YYYY-MM-DD)."""
        if target_amount <= 0 or already_saved < 0:
            raise ValueError("The target must be above zero, and the saved amount can't be negative.")
        plan = goal_plan(data, target_amount, already_saved, date.fromisoformat(target_date))
        return goal_text(f"{rupees(target_amount)} by {target_date}", plan)

    def cut_spending(type: str, percent_less: float) -> dict:
        """What spending less on one type would save, based on its average month."""
        if not 0 < percent_less <= 100:
            raise ValueError("The percentage must be between 0 and 100.")
        name = pick_type(type)
        full = data.full_months["month"]
        if full.empty:
            raise ValueError("There is no full month of entries yet.")
        rows = data.transactions[data.transactions["Type"] == name]
        average = rows.loc[rows["Date"].dt.strftime("%Y-%m").isin(full), "Amount"].sum() / len(full)
        saved = average * percent_less / 100
        return {
            "in_short": f"Spending {percent(percent_less)} less on {name} would save about {rupees(saved)} a month, "
                        f"or {rupees(saved * 12)} a year.",
            "type": name,
            "average_month": rupees(average),
            "cut": percent(percent_less),
            "saved_each_month": rupees(saved),
            "saved_each_year": rupees(saved * 12),
            "new_average_month": rupees(average - saved),
        }

    def savings_projection(months: int = 12) -> dict:
        """Estimated savings after a number of months if future months are like past ones. No returns assumed."""
        months = max(1, min(months, 60))
        table = project_savings(data, months)
        if table.empty:
            raise ValueError("There is no full month of entries yet.")
        end = table.iloc[-1]
        kind = "your savings could change by" if data.savings is None else "your savings could be"
        return {
            "in_short": f"In {_months(months)}, {kind} {rupees(end['average'])} if every month is like your average one.",
            "after": _months(months),
            "month": month_name(end["month"]),
            "starting_savings": _money(data.savings, NOT_ENTERED + ", so this counts from ₹0"),
            "like_the_average_month": rupees(end["average"]),
            "if_every_month_were_like_the_best": rupees(end["best"]),
            "if_every_month_were_like_the_worst": rupees(end["worst"]),
            "includes": "money put into investments, with no returns",
        }

    def financial_health() -> dict:
        """The health score out of 100 and the reason for each part."""
        result = health_score(data)
        return {
            "in_short": f"{result['label']}: {result['score']} out of 100, from {result['parts_known']} of "
                        f"{len(result['parts'])} parts." if result["score"] is not None else "Not enough data yet.",
            "score_out_of_100": result["score"],
            "label": result["label"],
            "based_on": f"{result['parts_known']} of {len(result['parts'])} parts",
            "parts": [
                {"part": part["part"], "why": part["why"],
                 "points": "not counted" if part["points"] is None else f"{part['points']:g} out of {part['out_of']}"}
                for part in result["parts"]
            ],
        }

    def month_insights(month: str = "") -> dict:
        """What stands out in one month only (YYYY-MM): overspending, changes, unusual payments. Empty = latest month."""
        month = pick_month(month)
        found = [f"{item['title']}. {item['detail']}" for item in find_insights(data, month)]
        return {"in_short": month_in_short(month), **flow_text(month), "what_stands_out": found or "nothing unusual"}

    def best_route() -> dict:
        """The best overall route to budget, save and invest. Compares three routes and gives the first steps, what to cut,
        how to divide the money each month, and when the emergency savings and goals are ready.
        Use this for a plan, a strategy, a suggested budget, or what to do first."""
        plan = compare_routes(data)
        if plan is None:
            raise ValueError("There is no full month of entries yet.")
        best = plan["best"]
        divide = {"emergency_savings": best["to_emergency"], **{goal["name"]: goal["each_month"] for goal in best["goals"]},
                  "long_term_investing": best["to_long_term"]}
        return {
            "in_short": best_route_in_short(plan),
            "best_route": best["name"],
            **({"note": began_later_note(plan)} if plan["began_later"] else {}),
            "first_steps": next_steps(plan),
            "routes": [
                {"route": route["name"], "cut_in_flexible_types": percent(route["cut_percent"]),
                 "free_to_save_each_month": _left(route["free"]),
                 "emergency_savings_full": when(plan, route["emergency_done"]),
                 "goals_on_time": f"{route['goals_on_time']} of {len(route['goals'])}" if route["goals"] else "no goals set"}
                for route in plan["routes"]
            ],
            "budget_on_the_best_route": [
                {"type": row["type"], "average_month": rupees(row["average"]), "in_this_plan": rupees(row["suggested"])}
                for row in best["budget"]
            ],
            "how_to_divide_next_month": [f"{name.replace('_', ' ')}: {rupees(amount)}"
                                         for name, amount in divide.items() if amount] or "nothing is left to divide",
            "emergency_savings_target": rupees(plan["emergency_target"]) + " (three months of average spending)",
        }

    def ways_to_save() -> dict:
        """Where this person could save more each month: the types that can be cut back, largest first, and what 10% and
        25% less on each would save. Use this for how to save more, spend less, or where to cut."""
        plan = compare_routes(data)
        if plan is None:
            raise ValueError("There is no full month of entries yet.")
        small, large = (route for route in plan["routes"] if route["cut_percent"])
        less = [percent(route["cut_percent"]) for route in (small, large)]
        rows = [(row, row["average"] - row["suggested"], more["average"] - more["suggested"])
                for row, more in zip(small["budget"], large["budget"]) if row["flexible"]]
        if not rows:
            raise ValueError("None of your spending types is marked as one you can cut back. "
                             "You can choose them on the My Plan page.")
        first, first_small, first_large = next((item for item in rows if item[0]["regular"]), rows[0])
        in_short = (f"Start with {first['type']}, which costs {rupees(first['average'])} in an average month: "
                    f"{less[0]} less saves {rupees(first_small)} a month, and {less[1]} less saves {rupees(first_large)}.")
        if len(rows) > 1:
            in_short += (f" On all {len(rows)} types you can cut back, {less[0]} less saves {rupees(small['cut_amount'])} "
                         f"a month, and {less[1]} less saves {rupees(large['cut_amount'])}.")
        others = [row["type"] for row in small["budget"] if not row["flexible"]]
        return {
            "in_short": in_short,
            "left_over_in_an_average_month_now": _left(data.average("left")),
            f"saved_in_a_year_with_{less[0]}_less_on_all_of_them": rupees(small["cut_amount"] * 12),
            f"saved_in_a_year_with_{less[1]}_less_on_all_of_them": rupees(large["cut_amount"] * 12),
            "where_you_could_save": [
                {"type": row["type"], "average_month": rupees(row["average"]),
                 "how_often": "most months" if row["regular"] else "some months",
                 f"{less[0]}_less_saves": rupees(saved), f"{less[1]}_less_saves": rupees(saved_more)}
                for row, saved, saved_more in rows
            ],
            **({"not_counted_as_types_you_can_cut": f"{', '.join(others)}. You can change this on the My Plan page."}
               if others else {}),
        }

    def where_to_keep_money(years: float = 10) -> dict:
        """Kinds of deposits, funds and schemes that suit money needed after this many years, with their risks.
        0 = money that may be needed any day. Use this for where to save or invest, and which kind of investment suits."""
        if not 0 <= years <= 60:
            raise ValueError("The number of years must be between 0 and 60.")
        found = options_for(data, "any day" if years == 0 else time_frame(years * 12))
        return {
            "in_short": f"{found['title']}: {found['why'][0].lower()}{found['why'][1:]}",
            "kinds_that_can_suit": [f"{item['option']}. Risk: {item['risk'].lower()}. Good: {item['good']}. Watch: {item['watch']}."
                                    for item in found["options"]],
            "note": "general information, not investment advice",
        }

    functions = [
        best_route, ways_to_save, where_to_keep_money,
        spending_summary, compare_months, spending_history, largest_payments, budget_check, purchase_check,
        goals_check, plan_new_goal, cut_spending, savings_projection, financial_health, month_insights,
    ]
    return {function.__name__: StructuredTool.from_function(function) for function in functions}


def _change(value):
    if round(value, 2) == 0:
        return "no change"
    return f"{rupees(abs(value))} {'more' if value > 0 else 'less'}"


def run_tool(tools, name, arguments):
    """Run one calculation. A bad request comes back as an error the AI and the page can show."""
    if name not in tools:
        return {"error": f"There is no calculation called {name}."}
    try:
        return tools[name].invoke(arguments)
    except ValueError as error:  # includes arguments of the wrong kind
        text = str(error).splitlines()[0]
        return {"error": "The question was missing something this needs." if "validation error" in text else text}
