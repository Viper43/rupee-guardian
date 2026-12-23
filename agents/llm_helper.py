import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq

load_dotenv()

llm = ChatGroq(
    model=os.getenv("rupee_Token"),
    groq_api_key=os.getenv("OPEN_AI_MODEL"),
    temperature=0.7
)

if __name__ == "__main__":
    response = llm.invoke("Hello, how can I assist you with finance today?")
    print(response.content)