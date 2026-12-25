"""Picks a calculation by keywords. Used when the AI is not available."""
import re

import pandas as pd

from agents.answer_check import read_figures

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MONTH_WORD = re.compile(
    r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|"
    r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b"
)


def find_months(question, data):
    """Months named in the question, as YYYY-MM. A name means its most recent month in the data."""
    this_month = pd.Period(data.today, freq="M")
    # "may" is usually a verb, so it only counts as a month in "May 2026", "in may" and the like.
    text = re.sub(r"(?<!in )(?<!for )(?<!of )(?<!and )(?<!vs )\bmay\b(?! 20\d\d)", "", question.lower())
    found = []
    if "last month" in text or "previous month" in text:
        found.append(str(this_month - 1))
    if "this month" in text:
        found.append(str(this_month))
    for word in MONTH_WORD.findall(text):
        number = MONTHS.index(word[:3]) + 1
        matches = [month for month in data.months if int(month[-2:]) == number]
        year = this_month.year if number <= this_month.month else this_month.year - 1
        found.append(matches[-1] if matches else f"{year}-{number:02d}")
    return list(dict.fromkeys(found))


def find_type(question, data):
    """The spending type named in the question, or an empty text."""
    words = set(re.findall(r"[a-z]+", question.lower()))
    for name in data.types:
        parts = [part for part in re.findall(r"[a-z]+", name.lower()) if len(part) > 2 and part != "and"]
        if words & set(parts):
            return name
    return ""


def choose_calculation(question, data):
    """Returns (calculation, arguments), or None when the question matches nothing."""
    text = question.lower()

    def has(*words):
        return any(re.search(rf"\b{word}", text) for word in words)

    months = find_months(question, data)
    month = {"month": months[0]} if months else {}
    name = find_type(question, data)
    figures = read_figures(question)
    amounts = [figure.value for figure in figures if figure.kind in ("money", "plain")]
    percents = [figure.value for figure in figures if figure.kind == "percent"]
    durations = [int(figure.value) for figure in figures if figure.kind == "months"]

    if has("afford", "buy", "purchase") and amounts:
        return "purchase_check", {"price": max(amounts)}
    if name and percents and has("cut", "less", "reduce"):
        return "cut_spending", {"type": name, "percent_less": percents[0]}
    if has("route", "strategy", "plan\\b", "do first"):
        return "best_route", {}
    years = re.search(r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)\b", text)
    if years and not durations:
        durations = [round(float(years[1]) * 12)]
    if has("ppf", "nps", "fixed deposit", "fd\\b", "recurring deposit", "mutual fund") or (
            has("invest", "keep", "park", "put my") and has("where", "which", "how should", "options?", "best", "kinds?", "suggest", "recommend")):
        found = float(years[1]) if years else 0 if has("emergency") else 10
        return "where_to_keep_money", {"years": min(found, 60)}
    if has("tax") and has("sav") and not name:
        return None  # nothing here can say how to pay less tax
    # Asking how to save more is different from asking what was saved, or what savings will be by some date.
    asks_how = has("how (?:can|could|do|to|would)\\b", "(?:can|could|would) i\\b", "(?:where|what) can\\b", "where am i\\b",
                   "why (?:can|don|am i not)", "ways?\\b", "tips?\\b", "ideas?\\b", "help", "want to\\b")
    spend_less = has("sav(?:e|ing)\\b", "cut", "less\\b", "reduc", "lower", "overspen", "wast") or (
        has("savings") and has("more\\b", "increas", "improv", "grow", "boost"))
    by_a_date = has("how much") and (durations or has("next year", "in a year", "future"))
    if asks_how and spend_less and not by_a_date and not has("did", "goal"):
        saving_for_it = re.search(r"\bsav(?:e|ing)\b.*\bfor\b", text)
        fixed = re.search(r"\b(?:emi|loan)", name.lower())
        if name and not saving_for_it and not fixed:
            return "cut_spending", {"type": name, "percent_less": 10}
        return "ways_to_save", {}
    if has("advice", "suggest", "recommend") or (
            has("budget", "save", "saving") and has("should", "best", "ideal")):
        return "best_route", {}
    if has("goal"):
        return "goals_check", {}
    if has("budget"):
        return "budget_check", month
    if has("health", "score") or (has("sav") and has("enough") and not months):
        return "financial_health", {}
    if has("compare", "versus", "vs") and len(months) >= 2:
        return "compare_months", {"first_month": min(months), "second_month": max(months)}
    if has("project", "future", "next year", "in a year") or (durations and has("save", "saving")):
        return "savings_projection", {"months": durations[0] if durations else 12}
    if has("biggest", "largest", "highest", "top"):
        return "largest_payments", {"month": months[0] if months else "all", "type": name}
    if has("unusual", "insight", "stand out", "stands out", "overspen", "waste"):
        return "month_insights", month
    if has("trend", "average", "every month", "each month", "over time") or (name and not months):
        return "spending_history", {"type": name}
    if has("spen", "expense", "income", "left", "save", "saving", "summary", "where", "invest") or months:
        return "spending_summary", month
    return None
