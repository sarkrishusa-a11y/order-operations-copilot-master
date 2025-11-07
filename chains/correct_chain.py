from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from config import settings

def _strip_sql_fence(text: str) -> str:
    s = text.strip()
    if s.startswith("```"):
        s = s.split("```", 1)[1]
        if s.startswith("sql"):
            s = s[3:]
        if "```" in s:
            s = s.split("```", 1)[0]
    return s.strip()

async def correct_sql(
    raw_sql: str,
    error_message: str,
    schema_snippet: str,
    tenant_schema: str,
    row_limit: int = 200,
) -> str:
    template = open("prompts/sql_correct_prompt.tpl").read()
    prompt = PromptTemplate(
        input_variables=[
            "raw_sql",
            "error_message",
            "schema_snippet",
            "tenant_schema",
            "row_limit",
        ],
        template=template,
    )

    llm = ChatOpenAI(
        model_name=settings.CHAT_GPT_MODEL_NAME,
        openai_api_key=settings.OPENAI_API_KEY,
        # temperature=0,
    )
    chain = prompt | llm
    result = await chain.ainvoke({
        "raw_sql": raw_sql,
        "error_message": error_message,
        "schema_snippet": schema_snippet,
        "tenant_schema": tenant_schema,
        "row_limit": row_limit,
    })
    sql = _strip_sql_fence(result.content)
    return sql