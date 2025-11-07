import json
from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from tools.extract_json import extract_json
from config import settings

async def generate_followups(query: str, columns: list, rows: list) -> list[dict]:
    template = open("prompts/followup_prompt.tpl").read()
    prompt = PromptTemplate(
        input_variables=["query", "columns", "rows"],
        template=template,
    )
    llm = ChatOpenAI(
        model_name=settings.CHAT_GPT_MODEL_NAME,
        openai_api_key=settings.OPENAI_API_KEY,
        # temperature=0,
    )
    chain = prompt | llm
    result = await chain.ainvoke({"columns": columns, "rows": rows, "query": query})
    raw = extract_json(result.content)
    out = json.loads(raw)
    # Keep it sane: list of dicts only
    return [x for x in out if isinstance(x, dict)][:3]