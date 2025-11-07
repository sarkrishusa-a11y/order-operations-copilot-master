from langchain_openai import ChatOpenAI
from langchain.prompts import PromptTemplate
from tools.resources import schema_loader
from tools.sql_executor import db_dialect
from config import settings

def _strip_sql_fence(text: str) -> str:
    s = text.strip()
    # Handle ```sql ... ``` and ``` ... ```
    if s.startswith("```"):
        # remove first fence
        s = s.split("```", 1)[1]
        # if it started with "sql\n", drop that prefix
        if s.startswith("sql"):
            s = s[3:]
        # remove closing fence if present
        if "```" in s:
            s = s.split("```", 1)[0]
    return s.strip()

async def generate_sql(
    query: str,
    rag_context_docs: str,
    snippet: str,
    tenant_schema: str,
    row_limit: int = 200,
) -> str:
    """
    Generate a single SELECT SQL statement using tenant-aware, schema-qualified rules.
    """
    template = open("prompts/sql_prompt.tpl").read()
    prompt = PromptTemplate(
        input_variables=[
            "rag_context",
            "schema_snippet",
            "query",
            "dialect",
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
        "rag_context": rag_context_docs or "",
        "schema_snippet": snippet,
        "query": query,
        "dialect": db_dialect,
        "tenant_schema": tenant_schema,
        "row_limit": row_limit,
    })

    sql = _strip_sql_fence(result.content)
    return sql