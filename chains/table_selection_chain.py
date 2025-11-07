import json
from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from tools.extract_json import extract_json
from config import settings
from tools.resources import schema_loader

async def select_tables(query: str, tenant_schema: str, table_names: list[str]) -> list[str]:
    """
    Use LLM to select relevant tables for THIS tenant's schema.
    """
    # 1) Fetch tables for this tenant schema
    table_list = ", ".join(sorted(table_names))

    # 2) Build prompt
    template = open("prompts/select_tables_prompt.tpl").read()
    prompt = PromptTemplate(
        input_variables=["table_list", "query"],
        template=template,
    )

    llm = ChatOpenAI(
        model_name=settings.CHAT_GPT_MODEL_NAME,
        openai_api_key=settings.OPENAI_API_KEY,
        temperature=1,
    )
    chain = prompt | llm
    try:
        result = await chain.ainvoke({"table_list": table_list, "query": query})
        # 3) Extract JSON array
        raw = extract_json(result.content)
        selected_tables = json.loads(raw)
        # Ensure they actually exist in this tenant schema
        selected = [t for t in selected_tables if t in table_names]
        return selected
    except Exception as e:
        import logging
        # Try to extract OpenAI error details if present
        err_msg = str(e)
        if hasattr(e, 'response') and hasattr(e.response, 'text'):
            try:
                err_msg += f" | OpenAI response: {e.response.text}"
            except Exception:
                pass
        logging.error(f"OpenAI table selection failed: {err_msg}")
        return []