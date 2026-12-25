"""The assistant's workflow:

choose -> calculate -> write -> check -> done
The AI does "choose" and "write". Python does "calculate" and "check".
If the AI fails, or its figures don't match twice, the results are shown without AI wording.
"""
from typing import Any, TypedDict

import groq
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, StateGraph

from agents.answer_check import find_unsupported, tidy
from agents.context.context_builder import build_context
from agents.context.json_converter import to_json
from agents.llm_helper import explain_error
from agents.plain_answer import plain_answer
from agents.prompts import CHOOSE_PROMPT, RETRY_PROMPT, WRITE_PROMPT
from agents.router import choose_calculation
from agents.tools import build_tools, run_tool

MAX_CALCULATIONS = 3
MAX_TRIES = 2
REMEMBERED_EXCHANGES = 3
FIGURES_DID_NOT_MATCH = "The AI's wording had figures that didn't match the calculations, so here are the calculations."


class AssistantState(TypedDict, total=False):
    question: str
    history: list[tuple[str, str]]   # earlier (question, answer) pairs
    calls: list[dict[str, Any]]      # calculations to run: name and arguments
    results: list[dict[str, Any]]    # what they returned
    answer: str
    unsupported: list[str]           # figures in the answer that didn't match
    tries: int
    written_by: str                  # "ai" or "calculations"
    note: str                        # why the AI's wording is missing


def build_graph(data, llm):
    tools = build_tools(data)
    context = to_json(build_context(data))

    def choose_by_keywords(state, note):
        picked = choose_calculation(state["question"], data)
        calls = [{"name": picked[0], "args": picked[1]}] if picked else []
        return {"calls": calls, "answer": "", "written_by": "calculations", "note": note}

    def choose(state):
        if llm is None:
            return choose_by_keywords(state, "")
        messages = [SystemMessage(CHOOSE_PROMPT.format(context=context))]
        for question, answer in state.get("history", [])[-REMEMBERED_EXCHANGES:]:
            messages += [HumanMessage(question), AIMessage(answer)]
        messages.append(HumanMessage(state["question"]))
        try:
            reply = llm.bind_tools(list(tools.values())).invoke(messages)
        except groq.GroqError as error:
            return choose_by_keywords(state, explain_error(error))
        calls = [{"name": call["name"], "args": call["args"]} for call in reply.tool_calls[:MAX_CALCULATIONS]]
        answer = tidy(reply.text)
        if not calls and (not answer or find_unsupported(answer, context, state["question"])):
            # It answered from memory with figures of its own, or said nothing.
            return choose_by_keywords(state, FIGURES_DID_NOT_MATCH if answer else "")
        return {"calls": calls, "answer": "" if calls else answer, "written_by": "ai", "note": ""}

    def calculate(state):
        return {"results": [
            {"calculation": call["name"], "asked_for": call["args"], "result": run_tool(tools, call["name"], call["args"])}
            for call in state["calls"]
        ]}

    def write(state):
        messages = [
            SystemMessage(WRITE_PROMPT),
            HumanMessage(f"Question: {state['question']}\n\nResults:\n{to_json(state['results'])}"),
        ]
        if state.get("unsupported"):
            messages += [
                AIMessage(state["answer"]),
                HumanMessage(RETRY_PROMPT.format(figures=", ".join(state["unsupported"]))),
            ]
        tries = state.get("tries", 0) + 1
        try:
            return {"answer": tidy(llm.invoke(messages).text), "tries": tries}
        except groq.GroqError as error:
            return {"written_by": "calculations", "note": explain_error(error), "tries": tries}

    def check(state):
        found = find_unsupported(state["answer"], to_json(state["results"]) + context, state["question"])
        if not state["answer"]:
            found = ["(empty answer)"]
        if found and state["tries"] >= MAX_TRIES:
            return {"unsupported": found, "written_by": "calculations", "note": FIGURES_DID_NOT_MATCH}
        return {"unsupported": found}

    def show_calculations(state):
        return {"answer": plain_answer(state.get("results", []))}

    def after_choose(state):
        if state["calls"]:
            return "calculate"
        return END if state["written_by"] == "ai" else "show_calculations"

    def after_calculate(state):
        return "write" if state["written_by"] == "ai" else "show_calculations"

    def after_write(state):
        return "check" if state["written_by"] == "ai" else "show_calculations"

    def after_check(state):
        if state["written_by"] == "calculations":
            return "show_calculations"
        return "write" if state["unsupported"] else END

    graph = StateGraph(AssistantState)
    for step in (choose, calculate, write, check, show_calculations):
        graph.add_node(step.__name__, step)
    graph.add_edge(START, "choose")
    graph.add_conditional_edges("choose", after_choose, ["calculate", "show_calculations", END])
    graph.add_conditional_edges("calculate", after_calculate, ["write", "show_calculations"])
    graph.add_conditional_edges("write", after_write, ["check", "show_calculations"])
    graph.add_conditional_edges("check", after_check, ["write", "show_calculations", END])
    graph.add_edge("show_calculations", END)
    return graph.compile()


def ask(data, question, history=(), llm=None):
    """Answer one question. Without an AI model it shows the matching calculation."""
    state = build_graph(data, llm).invoke({"question": question.strip(), "history": list(history)})
    return {
        "answer": state["answer"],
        "results": state.get("results", []),
        "written_by": state["written_by"],
        "note": state["note"],
    }
