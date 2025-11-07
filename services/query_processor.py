import logging
import asyncpg
import os
import json
import hashlib
from functools import lru_cache
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


class QueryProcessor:
    """
    Translates natural language queries into SQL and executes them.
    Integrates with schema context fetched from PgMCPClient.
    """

    def __init__(self):
        self.db_url = os.getenv("DATABASE_URL", "postgres:Welcome159@54.167.120.123:5432/qa_datamodel")

    # --- STEP 1: Translate NL → SQL ---
    async def nl_to_sql(self, nl_query: str, schema_context: Dict[str, Any]) -> str:
        """
        Naive placeholder implementation of NL → SQL.
        Replace this logic with an LLM call or rules-based parser.
        """
        logger.info("Translating NL query → SQL: %s", nl_query)

        # Example logic: detect SKU or table keyword
        lower = nl_query.lower()
        sql = "SELECT * FROM inventories LIMIT 10;"

        if "sku" in lower and "inventor" in lower:
            sku_token = lower.split("sku number")[-1].strip().split()[0].upper()
            sql = f"SELECT * FROM inventories WHERE sku = '{sku_token}';"
        elif "customer" in lower:
            sql = "SELECT * FROM customers LIMIT 10;"
        elif "order" in lower:
            sql = "SELECT * FROM orders LIMIT 10;"

        logger.debug("Generated SQL: %s", sql)
        return sql

    # --- STEP 2: Execute SQL ---
    async def execute_sql(self, sql_query: str) -> List[Dict[str, Any]]:
        """
        Executes the SQL and returns results as list of dicts.
        Uses asyncpg for async Postgres calls.
        """
        logger.info("Executing SQL: %s", sql_query)

        try:
            conn = await asyncpg.connect(self.db_url, timeout=10)
            try:
                rows = await conn.fetch(sql_query)
                result = [dict(row) for row in rows]
                logger.info("Query returned %d rows", len(result))
                return result
            finally:
                await conn.close()

        except Exception as e:
            logger.error("SQL execution failed: %s", e, exc_info=True)
            raise RuntimeError(f"SQL execution error: {e}")

    # --- STEP 3: Cache schema context ---
    @lru_cache(maxsize=10)
    def get_cached_schema_context(self, schema_json: str) -> Dict[str, Any]:
        """
        Cache the parsed schema JSON (reduces repeated parsing).
        """
        try:
            schema_data = json.loads(schema_json)
            logger.debug("Loaded schema context from cache")
            return schema_data
        except json.JSONDecodeError:
            logger.warning("Invalid schema JSON provided")
            return {}

    # --- STEP 4: Hash schema for caching keys ---
    def _schema_hash(self, schema_context: Dict[str, Any]) -> str:
        return hashlib.md5(json.dumps(schema_context, sort_keys=True).encode()).hexdigest()
