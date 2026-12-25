import groq
import httpx
import pytest
from langchain_core.messages import AIMessage

from agents.answer_check import find_unsupported, tidy
from agents.context.context_builder import build_context
from agents.context.json_converter import to_json
from agents.graph import ask
from agents.router import choose_calculation
from agents.tools import build_tools, run_tool
from utils.csv_utils import add_expenses
from utils.settings_store import save_settings


class FakeAI:
    """Stands in for the Groq model and gives prepared replies in order."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        self.seen.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def calls(name, **arguments):
    return AIMessage("", tool_calls=[{"name": name, "args": arguments, "id": "1"}])


def limit_reached():
    response = httpx.Response(429, request=httpx.Request("POST", "https://example.test"))
    return groq.RateLimitError("secret account details", response=response, body=None)


WATCH = "Can I buy a ₹40k watch?"


def test_good_answer_is_shown(data):
    ai = FakeAI(calls("purchase_check", price=40000), AIMessage("Not today. Saving ₹40,000 takes 11 months."))
    reply = ask(data, WATCH, llm=ai)
    assert reply["written_by"] == "ai"
    assert reply["answer"] == "Not today. Saving ₹40,000 takes 11 months."
    assert reply["results"][0]["result"]["time_to_save_up"] == "11 months"


def test_wrong_figure_gets_one_more_try(data):
    ai = FakeAI(calls("purchase_check", price=40000), AIMessage("It takes 7 months."), AIMessage("It takes 11 months."))
    reply = ask(data, WATCH, llm=ai)
    assert reply["answer"] == "It takes 11 months."
    assert "7 months" in ai.seen[-1][-1].text


def test_two_wrong_answers_show_the_calculations(data):
    ai = FakeAI(calls("purchase_check", price=40000), AIMessage("It takes 7 months."), AIMessage("You have ₹99,999."))
    reply = ask(data, WATCH, llm=ai)
    assert reply["written_by"] == "calculations"
    assert "11 months" in reply["answer"] and "99,999" not in reply["answer"]
    assert "didn't match" in reply["note"]


@pytest.mark.parametrize("replies", [
    [limit_reached()],
    [calls("purchase_check", price=40000), limit_reached()],
])
def test_free_limit_reached_still_answers(data, replies):
    reply = ask(data, WATCH, llm=FakeAI(*replies))
    assert reply["written_by"] == "calculations"
    assert "11 months" in reply["answer"]
    assert "free AI limit" in reply["note"] and "secret" not in reply["note"]


def test_figures_from_memory_are_not_trusted(data):
    reply = ask(data, "How much did I spend in October?", llm=FakeAI(AIMessage("You spent ₹12,345.")))
    assert "12,345" not in reply["answer"] and "₹91,506.38" in reply["answer"]


def test_greeting_needs_no_calculation(data):
    reply = ask(data, "Hello", llm=FakeAI(AIMessage("Hello! Ask me about your spending.")))
    assert (reply["written_by"], reply["results"]) == ("ai", [])


def test_earlier_questions_are_passed_on(data):
    ai = FakeAI(calls("spending_summary", month="2026-09"), AIMessage("You spent ₹1,01,257.89."))
    ask(data, "And September?", history=[("Spending in October?", "₹91,506.38")], llm=ai)
    assert "Spending in October?" in [message.text for message in ai.seen[0]]


def test_works_without_an_ai(data):
    assert "₹91,506.38" in ask(data, "Where did I spend the most in October?")["answer"]
    assert "I can answer questions" in ask(data, "Who won the world cup?")["answer"]


@pytest.mark.parametrize("question, expected", [
    (WATCH, ("purchase_check", {"price": 40000})),
    ("Can I afford a car for 8.5 lakh?", ("purchase_check", {"price": 850000})),
    ("How much did I spend last month?", ("spending_summary", {"month": "2026-11"})),
    ("compare october and september", ("compare_months", {"first_month": "2026-09", "second_month": "2026-10"})),
    ("What if I cut lifestyle by 20%?", ("cut_spending", {"type": "Lifestyle", "percent_less": 20})),
    ("biggest transport payments", ("largest_payments", {"month": "all", "type": "Transport"})),
    ("How is my health score?", ("financial_health", {})),
    ("How much will I save in 6 months?", ("savings_projection", {"months": 6})),
    ("What may I eat?", None),
    ("What is my best route to budget, save and invest?", ("best_route", {})),
    ("Suggest a budget for me", ("best_route", {})),
    ("How much should I save each month?", ("best_route", {})),
    ("What should I do first?", ("best_route", {})),
    ("Where should I invest for 4 years?", ("where_to_keep_money", {"years": 4.0})),
    ("Where should I keep my emergency money?", ("where_to_keep_money", {"years": 0})),
    ("Is a fixed deposit or PPF better?", ("where_to_keep_money", {"years": 10})),
    ("Suggest an investment for 2 years", ("where_to_keep_money", {"years": 2.0})),
    ("How much did I invest in October?", ("spending_summary", {"month": "2026-10"})),
    ("How is my Transport budget?", ("budget_check", {})),
    ("how can i save more money", ("ways_to_save", {})),
    ("Tips to save money", ("ways_to_save", {})),
    ("I want to save more", ("ways_to_save", {})),
    ("How can I reduce my expenses?", ("ways_to_save", {})),
    ("What can I cut?", ("ways_to_save", {})),
    ("How much can I save each month?", ("ways_to_save", {})),
    ("How can I save more than last month?", ("ways_to_save", {})),
    ("Why am I not saving?", ("ways_to_save", {})),
    ("Where am I wasting money?", ("ways_to_save", {})),
    ("How can I save money for a trip?", ("ways_to_save", {})),
    ("How do I reduce my home loan EMI?", ("ways_to_save", {})),
    ("How can I spend less on transport?", ("cut_spending", {"type": "Transport", "percent_less": 10})),
    ("How much can I save in 2 years?", ("savings_projection", {"months": 24})),
    ("Am I saving enough?", ("financial_health", {})),
    ("Where can I put my savings?", ("where_to_keep_money", {"years": 10})),
    ("How can I save tax?", None),
    ("How much did I save last month?", ("spending_summary", {"month": "2026-11"})),
    ("Why did I spend less in October?", ("spending_summary", {"month": "2026-10"})),
])
def test_keywords(data, question, expected):
    assert choose_calculation(question, data) == expected


def test_saving_more_is_answered_with_what_to_cut(data):
    answer = ask(data, "how can i save more money")["answer"]
    assert answer.startswith("Start with Lifestyle, which costs ₹19,659.68 in an average month: 10% less saves ₹1,965.97")
    assert "November" not in answer


def test_ways_to_save_adds_up_and_follows_my_plan(load):
    result = run_tool(build_tools(load()), "ways_to_save", {})
    assert [row["type"] for row in result["where_you_could_save"]] == ["Lifestyle", "Family and shopping", "Trip", "Misc"]
    assert "10% less saves ₹3,517.53 a month, and 25% less saves ₹8,793.83" in result["in_short"]
    assert round(1965.97 + 804.54 + 672.02 + 75, 2) == 3517.53
    assert "Home Loan EMI" in result["not_counted_as_types_you_can_cut"]

    save_settings(flexible_types=["Transport"])
    result = run_tool(build_tools(load()), "ways_to_save", {})
    assert result["in_short"].startswith("Start with Transport") and "On all" not in result["in_short"]

    save_settings(flexible_types=load().types)
    assert "not_counted_as_types_you_can_cut" not in run_tool(build_tools(load()), "ways_to_save", {})

    save_settings(flexible_types=[])
    assert "My Plan page" in run_tool(build_tools(load()), "ways_to_save", {})["error"]


def test_special_spaces_are_tidied():
    assert tidy(" ₹1\u202f01\u202f257.89 is 26.5\u202f% over 11\u2011months\u202fnow ") == "₹1,01,257.89 is 26.5% over 11-months now"


RESULTS = '{"spent": "₹1,01,257.89", "left": "-₹11,257.89", "share": "26.5%", "time": "11 months", "on": "28 September 2026"}'


@pytest.mark.parametrize("answer, unsupported", [
    ("You spent ₹1,01,257.89 in September 2026.", []),
    ("You spent ₹1,01,258, or about ₹1.01 lakh.", []),
    ("You overspent by ₹11,257.89, and Trip was 26.5% of it.", []),
    ("You spent ₹1,01,300.", ["₹1,01,300"]),
    ("That is 28% of the total.", ["28%"]),
    ("It takes 12 months.", ["12 months"]),
    ("Pay ₹28 on day 28.", ["₹28"]),
    ("Here are 2 ideas for a ₹40,000 watch.", []),
    ("Save 5000 rupees.", ["5000 rupees"]),
])
def test_every_figure_is_checked(answer, unsupported):
    assert find_unsupported(answer, RESULTS, "Can I buy a ₹40k watch?") == unsupported


def test_every_calculation_runs(load):
    save_settings(current_savings=50000, budgets={"Lifestyle": 15000},
                  goals=[{"name": "Goa", "target": 30000, "saved": 5000, "date": "2027-06-01"}])
    tools = build_tools(load())
    arguments = {
        "compare_months": {"first_month": "2026-09", "second_month": "2026-10"},
        "purchase_check": {"price": 40000},
        "plan_new_goal": {"target_amount": 100000, "target_date": "2027-12-01"},
        "cut_spending": {"type": "lifestyle", "percent_less": 20},
    }
    for name in tools:
        result = run_tool(tools, name, arguments.get(name, {}))
        assert "error" not in result, name
        assert "nan" not in to_json(result).lower(), name


def test_worst_month_is_named_with_reasons(data):
    result = run_tool(build_tools(data), "spending_history", {})
    assert "September 2026 was the highest" in result["in_short"]
    assert "August 2026 the lowest" in result["in_short"]
    why = result["why_the_highest_month_was_high"]
    assert why[0].startswith("Trip: ₹26,880.80")
    assert not any(reason.startswith("Office") for reason in why)  # only ₹505 more, so not a reason


@pytest.mark.parametrize("savings, words", [
    (None, "Not from one month's money. Saving up takes 11 months, or 5 months"),
    (100000, "Not yet, if you want to keep three months of spending aside. You still need ₹40,000."),
    (400000, "Yes. You can pay ₹40,000 from your savings"),
])
def test_purchase_conclusion(load, savings, words):
    save_settings(current_savings=savings)
    result = run_tool(build_tools(load()), "purchase_check", {"price": 40000})
    assert result["in_short"].startswith(words)


@pytest.mark.parametrize("target, words", [
    (30000, "Yes, realistic"), (60000, "Only if you invest less"), (600000, "Not at the moment"),
])
def test_goal_conclusion(data, target, words):
    plan = {"target_amount": target, "target_date": "2027-12-24"}
    assert run_tool(build_tools(data), "plan_new_goal", plan)["in_short"].startswith(words)


def test_conclusion_comes_first_without_an_ai(data):
    assert ask(data, WATCH)["answer"].startswith("Not from one month's money")


def test_goals_are_short_blocks_and_not_a_wide_table(load):
    save_settings(goals=[{"name": "Goa trip", "target": 30000, "saved": 12000, "date": "2027-12-24"}])
    answer = ask(load(), "Am I on track for my goals?")["answer"]
    assert "**Goa trip**\n\n" in answer and "- Still to save: **₹18,000**" in answer
    assert "|" not in answer


def test_comparison_adds_up(data):
    result = run_tool(build_tools(data), "compare_months", {"first_month": "2026-09", "second_month": "2026-10"})
    assert result["change_in_spending"] == "₹9,751.51 less"
    assert {"type": "Trip", "first": "₹26,880.80", "second": "₹0", "change": "₹26,880.80 less"} in result["change_by_type"]


@pytest.mark.parametrize("name, arguments, words", [
    ("spending_summary", {"month": "2025-01"}, "No entries for 2025-01"),
    ("purchase_check", {"price": -5}, "above zero"),
    ("purchase_check", {}, "missing something"),
    ("cut_spending", {"type": "Yachts", "percent_less": 10}, "No type called Yachts"),
    ("delete_everything", {}, "no calculation called"),
])
def test_bad_requests_are_explained(data, name, arguments, words):
    assert words in run_tool(build_tools(data), name, arguments)["error"]


def test_ai_is_not_sent_names_or_descriptions(load):
    save_settings(name="Asha")
    add_expenses([{"Date": "2026-11-20", "Type": "Lifestyle", "Amount": 9999, "Description": "private note"}])
    data = load()
    sent = to_json(build_context(data)) + to_json(run_tool(build_tools(data), "largest_payments", {}))
    assert "9,999" in sent
    assert "Asha" not in sent and "private note" not in sent
