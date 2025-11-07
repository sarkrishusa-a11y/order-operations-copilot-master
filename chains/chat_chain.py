# File: chains/chat_chain.py
import json
from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from tools.extract_json import extract_json
from config import settings
from db.messages_repository import message_repo

async def generate_draft(user_id: str, session_id: str, user_message: str) -> dict:
    # 1) Load the last N messages
    history = await message_repo.get_history(user_id, session_id, limit=20)
    # turn them into plain text
    history_text = "\n".join(
        f"{msg['role'].capitalize()}: {msg['content']}" for msg in history
    )

    # 2) Build and run the prompt
    template = open("prompts/chat_draft_prompt.tpl").read()
    prompt = PromptTemplate(
        input_variables=["history", "user_message"],
        template=template
    )
    llm = ChatOpenAI(
        model_name=settings.CHAT_GPT_MODEL_NAME,
        openai_api_key=settings.OPENAI_API_KEY,
        # temperature=0
    )
    generator = prompt | llm
    result = await generator.ainvoke({
        "history": history_text,
        "user_message": user_message
    })

    # 3) Extract and parse the JSON
    raw = extract_json(result.content)
    draft = json.loads(raw)

    # 4) Persist the assistant’s draft to history
    await message_repo.create_message(user_id, session_id, "assistant", draft["response"])

    return draft