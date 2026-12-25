import streamlit as st

from agents.graph import ask
from agents.llm_helper import get_llm
from agents.plain_answer import label, result_to_text
from finance.money_data import load_money_data
from ui.common import page_title

EXAMPLES = [
    "What is my best route to budget, save and invest?",
    "Can I buy a ₹40,000 watch?",
    "Where did I spend the most last month?",
    "How much would I save by cutting Lifestyle by 20%?",
]


def show_answer(message):
    if message["note"]:
        st.caption(message["note"])
    st.markdown(message["answer"])
    if message["results"] and message["written_by"] == "ai":
        with st.expander("Figures behind this answer"):
            for item in message["results"]:
                st.markdown(f"##### {label(item['calculation'])}")
                st.markdown(result_to_text(item["result"]))


data = load_money_data()
llm = get_llm()
messages = st.session_state.setdefault("messages", [])

heading, clear = st.columns([5, 1], vertical_alignment="bottom")
with heading:
    page_title("AI Assistant", "Ask about your spending, budgets, goals and plans.")
if messages and clear.button("Clear chat", width="stretch"):
    messages.clear()
    st.rerun()

if llm:
    st.caption("Python works out every figure, and the AI only words the answer. Your question, the recent chat and "
               "the figures needed for it are sent to Groq, an online AI service. This is information, not financial advice.")
else:
    st.info("No AI key found, so answers show the matching calculation. Add rupee_Token to .env to turn the AI on.")

for message in messages:
    st.chat_message("user", avatar=":material/person:").text(message["question"])
    with st.chat_message("assistant", avatar=":material/shield:"):
        show_answer(message)

question = st.session_state.pop("pending_question", None)
if not messages and not question:
    st.write("Try one of these:")
    left, right = st.columns(2)
    for number, example in enumerate(EXAMPLES):
        if (left, right)[number % 2].button(example, key=f"example_{number}", width="stretch"):
            st.session_state["pending_question"] = example
            st.rerun()

question = st.chat_input("Ask about your money", max_chars=500) or question
if question and question.strip():
    st.chat_message("user", avatar=":material/person:").text(question)
    with st.chat_message("assistant", avatar=":material/shield:"):
        with st.spinner("Working it out"):
            history = [(message["question"], message["answer"]) for message in messages if message["written_by"] == "ai"]
            reply = ask(data, question, history, llm)
    messages.append({"question": question, **reply})
    st.rerun()  # draws the page again without the example questions
