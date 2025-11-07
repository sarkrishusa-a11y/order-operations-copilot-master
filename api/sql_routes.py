# api/sql_routes.py
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import JSONResponse
from models.request import QueryIn, QueryOut
from tools.sanitizer import SqlSanitizer
import asyncio
import logging
import re
from chains.table_selection_chain import select_tables
from chains.sql_chain import generate_sql
from chains.format_chain import generate_summary
from chains.followup_chain import generate_followups
from chains.correct_chain import correct_sql
from chains.rag_chain import get_rag_context
from config import settings
from mcp_client.mcp_pg import mcp_client
from tools.schema_snippet import build_schema_snippet
from tools.dependencies import get_user_session

ROW_LIMIT = settings.ROW_LIMIT
MAX_CORRECTIONS = 3

router = APIRouter()

logger = logging.getLogger("sql_routes")
logging.basicConfig(level=logging.DEBUG)


@router.post("/api/sql-query", response_model=QueryOut)
async def sql_query(
    body: QueryIn,
    ctx=Depends(get_user_session),  # (user_id, session_id, tenant_id, tenant_schema)
):
    try:
        _, _, _, tenant_schema = ctx

        # Ensure MCP client is initialized
        if not hasattr(mcp_client, '_client') or not mcp_client._client:
            await mcp_client.start()

        await mcp_client.start()
        try:
            # 1) Tables for THIS tenant schema (via MCP resource: /schemas/{schema})
            all_tables = await mcp_client.list_tables(tenant_schema)
            if not all_tables:
                raise HTTPException(
                    status_code=422, detail=f"No tables found for schema '{tenant_schema}'"
                )

            # 2) Let the LLM pick candidate tables; keep only real ones and cap for context
            candidate_tables = await select_tables(body.query, tenant_schema, all_tables)

            # Ensure we have all relevant tables for SKU queries
            if 'sku' in body.query.lower():
                sku_tables = ['sku_master', 'sku_packing', 'sku_pricing', 'sc_sku_pricing']
                candidate_tables.extend([t for t in sku_tables if t in all_tables])

            # If inventory is mentioned, include warehouse tables as well
            if 'inventor' in body.query.lower():  # matches inventory, inventories
                warehouse_tables = ['warehouse', 'warehouse_location', 'warehouse_location_address']
                candidate_tables.extend([t for t in warehouse_tables if t in all_tables])

            # Remove duplicates while preserving order
            table_names = list(dict.fromkeys(t for t in candidate_tables if t in all_tables)) or all_tables[:8]

            # 3) Build a rich snippet (columns + PK/FK) using MCP and fetch RAG docs.
            #    We run both concurrently to reduce wall-clock latency.
            schema_task = asyncio.create_task(build_schema_snippet(tenant_schema, table_names))
            rag_task = asyncio.create_task(get_rag_context(body.query))

            schema_snippet, rag_context = await asyncio.gather(schema_task, rag_task)

            # Debug logs to help diagnose bad/invalid LLM outputs
            logger.debug("schema_snippet:\n%s", schema_snippet)
            logger.debug("rag_context (len=%d): %s", len(rag_context or ""), (rag_context or "")[:400])

            # 4) NL → SQL (pass retrieved RAG context into the prompt)

            # --- Robust LLM output validation and retry logic ---
            def looks_like_sql(s):
                return s and 'select' in s.lower() and 'from' in s.lower()

            raw_sql = await generate_sql(
                body.query,
                rag_context_docs=rag_context,
                snippet=schema_snippet,
                tenant_schema=tenant_schema,
                row_limit=ROW_LIMIT,
            )
            logger.debug("raw_sql produced by LLM:\n%s", raw_sql)

            def handle_inventory_query(query: str) -> str:
                """Generate appropriate SQL for inventory-related queries"""
                sku_number = extract_sku_number(query)

                if not sku_number:
                    return "<NO_SQL>"

                # Return available SKU information instead of <NO_SQL>
                return f"""
                    SELECT 
                        sm.sku_number,
                        sm.sku_name,
                        sm.status,
                        sp.case_count,
                        scp."usage_(cs)_monthly" as monthly_usage,
                        scp."commitment_(cs)" as committed_volume,
                        scp.price as current_price,
                        sp.case_weight_lbs,
                        sp.pallet_weight_lbs,
                        skp."dc_sku_#" as warehouse_sku
                    FROM tenant_2.sku_master sm
                    LEFT JOIN tenant_2.sku_packing sp ON sp.sku_number = sm.id
                    LEFT JOIN tenant_2.sc_sku_pricing scp ON scp.sku_number = sm.id 
                    LEFT JOIN tenant_2.sku_pricing skp ON skp."sc_sku_#" = sm.id
                    WHERE sm.sku_number = '{sku_number}'
                    LIMIT 200
                """

            def extract_sku_number(query: str) -> str:
                """Extract SKU number from query if present"""
                query_lower = query.lower()
                if 'sku' in query_lower:
                    sku_match = re.search(r'(?:sku|item)\s+(?:number|#)?\s*["\']?(\w+)["\']?', query_lower)
                    if sku_match:
                        return sku_match.group(1)
                return None

            def build_no_sql_error(query: str) -> dict:
                """Build detailed error response for NO_SQL cases"""
                # Analyze query intent
                query_lower = query.lower()
                is_inventory_query = any(word in query_lower for word in ['inventory', 'stock', 'on hand', 'available', 'discrepanc', 'count', 'physical'])
                is_warehouse_query = 'warehouse' in query_lower
                is_sku_query = 'sku' in query_lower

                # Extract SKU if present
                sku_number = extract_sku_number(query)

                # Build schema information
                schema_info = {
                    "tables": {
                        "sku_master": ["sku_number", "sku_name", "status", "gtin", "sub_type", "size", "size_type", "type"],
                        "sku_packing": ["case_count", "ti", "hi", "length_in", "width_in", "height_in", "case_weight_lbs", "pallet_weight_lbs"],
                        "sku_pricing": ["dc_sku_#", "moq_(cs)", "price"],
                        "sc_sku_pricing": ["dc_sku_number", "sku_name", "case_count", "usage_(cs)_monthly", "commitment_(cs)", "moq_(cs)", "price"]
                    }
                }

                # Build base error response
                error_detail = {
                    "message": "Unable to generate SQL for the requested query",
                    "query": query,
                    "reason": "The requested data is not available in the current schema",
                    **schema_info
                }

                # Add context-specific information based on query type
                if is_inventory_query:
                    error_detail["inventory_note"] = "Real-time inventory tracking is not available in the current schema"
                    error_detail["alternative_data"] = {
                        "available_info": [
                            "Monthly usage history from sc_sku_pricing.usage_(cs)_monthly",
                            "Committed volumes from sc_sku_pricing.commitment_(cs)",
                            "Case and pallet specifications from sku_packing",
                            "Current pricing from sku_pricing",
                            "Warehouse/DC assignments from dc_locations"
                        ]
                    }

                if sku_number:
                    error_detail["requested_sku"] = sku_number
                    error_detail["available_data"] = {
                        "base_info": "Basic SKU details from sku_master",
                        "specifications": "Physical specifications from sku_packing",
                        "historical": "Usage history and commitments from sc_sku_pricing",
                        "current": "Current pricing and warehouse assignments from sku_pricing"
                    }
                    error_detail["suggested_query"] = {
                        "description": "I can show you all available SKU information including specifications, usage history and location data",
                        "sql": handle_inventory_query(query)
                    }

                if is_warehouse_query:
                    error_detail["warehouse_note"] = "While direct inventory counts are not available, I can show warehouse/DC assignments and locations"
                    error_detail["available_warehouse_data"] = [
                        "Warehouse locations and addresses",
                        "DC assignments for SKUs",
                        "Warehouse contact information"
                    ]

                return error_detail

            # Handle <NO_SQL> response
            if raw_sql == "<NO_SQL>":
                # Try to get inventory information first if it's a SKU query
                if 'sku' in body.query.lower():
                    raw_sql = handle_inventory_query(body.query)

                if raw_sql == "<NO_SQL>":
                    # Build helpful error response with available alternatives
                    error_detail = build_no_sql_error(body.query)
                    return JSONResponse(
                        status_code=404,
                        content={"error": error_detail}
                    )

                    error_detail = {
                        "message": "The requested inventory data is not available in the schema.",
                        "query": body.query,
                        "reason": "While we have detailed SKU information, real-time inventory levels are not tracked in the current schema.",
                        "schema_info": {
                            "tables": {
                                "sku_master": ["sku_number", "sku_name", "status", "gtin", "sub_type", "size", "size_type", "type"],
                                "sku_packing": ["case_count", "ti", "hi", "length_in", "width_in", "height_in", "case_weight_lbs", "pallet_weight_lbs"],
                                "sku_pricing": ["dc_sku_#", "moq_(cs)", "price"],
                                "sc_sku_pricing": ["dc_sku_number", "usage_(cs)_monthly", "commitment_(cs)", "price"]
                            }
                        }
                    }

                    if is_inventory_query:
                        error_detail["inventory_note"] = "Real-time inventory tracking is not available"
                        error_detail["alternative_data"] = [
                            "Monthly usage (cases) from sc_sku_pricing.usage_(cs)_monthly",
                            "Commitment volumes from sc_sku_pricing.commitment_(cs)",
                            "Case and pallet specifications from sku_packing",
                            "Current pricing and warehouse locations from sc_sku_pricing"
                        ]

                    if sku_number:
                        error_detail["requested_sku"] = sku_number
                        error_detail["suggested_query"] = {
                            "description": "Try querying available SKU information including usage history and location data",
                            "sql": handle_inventory_query(body.query)
                        }

                    if is_warehouse_query:
                        error_detail["warehouse_note"] = "While direct inventory counts are not available, warehouse/DC assignments and locations can be queried"

                    raise HTTPException(
                        status_code=404,
                        detail=error_detail
                    )

                    # Add inventory-specific note if relevant
                    if 'inventory' in body.query.lower():
                        error_detail["inventory_note"] = "Real-time inventory tracking is not available in the current schema"
                        error_detail["alternative_data"] = {
                            "usage_tracking": "Historical usage data in sc_sku_pricing.usage_(cs)_monthly",
                            "commitments": "Planned volumes in sc_sku_pricing.commitment_(cs)",
                            "location_info": "Warehouse locations in dc_locations and dc_location_address"
                        }

                    # Add SKU-specific information if available
                    sku_number = extract_sku_number(body.query)
                    if sku_number:
                        error_detail["requested_sku"] = sku_number
                        error_detail["suggested_query"] = "Try querying available SKU information including usage history and location data"

                    raise HTTPException(status_code=404, detail=error_detail)

                # Build specific query for this SKU
                # If we get here, it means neither raw_sql nor handle_inventory_query produced valid SQL
                # Keeping the error handling code here for reference, but the actual error
                # response is now handled in the NO_SQL section above

            # If LLM output doesn't look like SQL, retry with temperature=1
            if not looks_like_sql(raw_sql):
                logger.warning("LLM did not return SQL, retrying with temp=1 and strict prompt...")
                # Try again with temp=1 and a strict prompt
                raw_sql_retry = await generate_sql(
                    body.query,
                    rag_context_docs=rag_context,
                    snippet=schema_snippet,
                    tenant_schema=tenant_schema,
                    row_limit=ROW_LIMIT,
                    temperature=1  # Using temperature=1 as required by the model
                )
                logger.debug("raw_sql retry produced by LLM:\n%s", raw_sql_retry)
                if raw_sql_retry == "<NO_SQL>":
                    error_detail = build_no_sql_error(body.query)
                    raise HTTPException(status_code=404, detail=error_detail)
                if looks_like_sql(raw_sql_retry):
                    raw_sql = raw_sql_retry
                else:
                    raise HTTPException(
                        status_code=400,
                        detail="Failed to generate valid SQL query. The requested data structure may not be available in the schema."
                    )

            clean_sql = SqlSanitizer.validate(raw_sql, row_limit=ROW_LIMIT)
            logger.debug("clean_sql after sanitizer:\n%s", clean_sql)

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
            logger.exception("HTTP exception in sql_query handler")
            raise
        except ValueError as ve:
            # Sanitizer / prompt parsing issues
            logger.exception("Validation error in sql_query handler")
            raise HTTPException(status_code=400, detail=str(ve))
        except Exception as e:
            logger.exception("Unexpected error in sql_query handler")
            raise HTTPException(status_code=500, detail=str(e))

    finally:
        await mcp_client.stop()