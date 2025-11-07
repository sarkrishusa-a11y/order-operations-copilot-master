# api/sql_routes.py
from fastapi import APIRouter, HTTPException, Depends
from models.request import QueryIn, QueryOut
from tools.sanitizer import SqlSanitizer
from chains.table_selection_chain import select_tables
from chains.sql_chain import generate_sql
from chains.format_chain import generate_summary
from chains.followup_chain import generate_followups
from chains.correct_chain import correct_sql
from config import settings
from mcp_client.mcp_pg import mcp_client
from tools.schema_snippet import build_schema_snippet
from tools.dependencies import get_user_session

ROW_LIMIT = settings.ROW_LIMIT
MAX_CORRECTIONS = 3

router = APIRouter()


@router.post("/api/sql-query", response_model=QueryOut)
async def sql_query(
    body: QueryIn,
    ctx=Depends(get_user_session),  # (user_id, session_id, tenant_id, tenant_schema)
):
    _, _, _, tenant_schema = ctx

    try:
        # 1) Tables for THIS tenant schema (via MCP resource: /schemas/{schema})
        all_tables = await mcp_client.list_tables(tenant_schema)
        if not all_tables:
            raise HTTPException(
                status_code=422, detail=f"No tables found for schema '{tenant_schema}'"
            )

        # 2) Let the LLM pick candidate tables; keep only real ones and cap for context
        # If your select_tables accepts only (query), keep the try/except shim:
        candidate_tables = await select_tables(body.query, tenant_schema, all_tables)

        table_names = [t for t in candidate_tables if t in all_tables] or all_tables[:8]

        # 3) Build a rich snippet (columns + PK/FK) using MCP:
        #    Internally, build_schema_snippet() will call:
        #    /schemas/{schema}/tables/{table} per table for columns/constraints.
        schema_snippet = await build_schema_snippet(tenant_schema, table_names)

        # 4) NL → SQL
        # Make sure this call matches your actual function signature.
        # Variant A (old): generate_sql(query, rag_context_docs, snippet)
        # raw_sql = await generate_sql(body.query, "", schema_snippet)

        # Variant B (newer from earlier messages): generate_sql(query, rag_context_docs, snippet, tenant_schema, row_limit)
        raw_sql = await generate_sql(
            body.query,
            rag_context_docs="",  # no RAG yet
            snippet=schema_snippet,
            tenant_schema=tenant_schema,
            row_limit=ROW_LIMIT,
        )

        clean_sql = SqlSanitizer.validate(raw_sql, row_limit=ROW_LIMIT)

        # 5) Execute via MCP with a short correction loop
        attempt = 0
        while True:
            try:
                result = await mcp_client.pg_query_columns_rows(clean_sql)
                columns, rows = result["columns"], result["rows"]
                sample        = result["sample"]    # list[dict], already prettified
                total_rows    = result["total"]
                break
            except Exception as err:
                # Stop if we’ve tried enough or the error is not SQL-fixable
                if attempt >= MAX_CORRECTIONS:
                    raise HTTPException(
                        status_code=500,
                        detail=f"Query failed after {MAX_CORRECTIONS} corrections: {str(err)}",
                    )

                fixed = await correct_sql(
                    raw_sql=clean_sql,
                    error_message=str(err),
                    schema_snippet=schema_snippet,
                    # If your correct_sql accepts these extras, keep them; else remove:
                    tenant_schema=tenant_schema,
                    row_limit=ROW_LIMIT,
                )
                clean_sql = SqlSanitizer.validate(fixed, row_limit=ROW_LIMIT)
                attempt += 1

        # 6) Summarize + follow-ups
        summary   = await generate_summary(body.query, columns, total_rows, sample, preview_count=3)
        followups = await generate_followups(body.query, columns, rows)

        return QueryOut(
            reply=summary,
            data={
                "columns": columns,
                "rows": rows,
                "sample": sample,        # 👈 pretty preview
                "total": total_rows,
                "followup_actions": followups,
            },
        )

    except HTTPException:
        raise
    except ValueError as ve:
        # Sanitizer / prompt parsing issues
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
