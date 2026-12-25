import os

import groq
from dotenv import load_dotenv
from langchain_groq import ChatGroq

from utils.csv_utils import PROJECT_DIR

load_dotenv(PROJECT_DIR / ".env")

DEFAULT_MODEL = "openai/gpt-oss-20b"


def get_llm():
    """The Groq model named in .env, or None when there is no key."""
    key = os.getenv("rupee_Token")
    if not key:
        return None
    return ChatGroq(
        api_key=key,
        model=os.getenv("OPEN_AI_MODEL") or DEFAULT_MODEL,
        temperature=0,
        reasoning_effort="low",
        max_tokens=1500,
        timeout=30,
        max_retries=1,
    )


def explain_error(error):
    """Say what went wrong in plain words. The original message is not shown, as it can hold account details."""
    if isinstance(error, groq.RateLimitError):
        return "The free AI limit is used up for now, so this answer comes straight from the calculations."
    if isinstance(error, (groq.AuthenticationError, groq.PermissionDeniedError)):
        return "Groq did not accept the key in .env, so this answer comes straight from the calculations."
    if isinstance(error, groq.APIConnectionError):
        return "The AI service could not be reached, so this answer comes straight from the calculations."
    return "The AI could not answer this time, so this answer comes straight from the calculations."


if __name__ == "__main__":
    llm = get_llm()
    print(llm.invoke("Say hello in five words.").content if llm else "Add rupee_Token to .env first.")
