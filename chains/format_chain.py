from langchain.prompts import PromptTemplate
from langchain_openai import ChatOpenAI
from config import settings

async def generate_summary(query: str, columns: list, total_rows: int, sample_rows: list, preview_count: int = 3) -> str:
    template = open("prompts/summary_prompt.tpl").read()
    prompt = PromptTemplate(
        input_variables=["query", "columns", "total_rows", "sample_rows", "preview_count"],
        template=template
    )
    llm = ChatOpenAI(
        model_name=settings.CHAT_GPT_MODEL_NAME,
        openai_api_key=settings.OPENAI_API_KEY,
        temperature=1,
    )
    chain = prompt | llm
    try:
        res = await chain.ainvoke({
            "query": query,
            "columns": columns,
            "total_rows": total_rows,
            "sample_rows": sample_rows[:preview_count],
            "preview_count": min(preview_count, len(sample_rows)),
        })
        return res.content.strip()
    except Exception as e:
        import logging
        logging.error(f"OpenAI summary generation failed: {e}")
        return "Summary generation failed due to an upstream LLM error. Please try again later."