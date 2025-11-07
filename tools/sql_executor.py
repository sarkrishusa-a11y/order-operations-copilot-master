# tools/sql_executor.py
from db.pool import DBPool
from typing import List, Tuple, Any
import asyncpg  # assuming asyncpg under the hood

db_dialect = "PostgreSQL"


class SqlExecutor:
    def __init__(self):
        self.pool = None

    async def init(self) -> None:
        self.pool = await DBPool.init()

    async def close(self) -> None:
        if self.pool:
            await self.pool.close()

    async def run(
        self,
        sql: str,
        *,
        tenant_schema: str,
        statement_timeout_ms: int = 8000,
        read_only: bool = True,
        role: str = None,  # e.g., "app_ro" if you use roles
    ) -> Tuple[List[str], List[List[Any]]]:
        pool = self.pool or DBPool.get()
        async with pool.acquire() as conn:
            async with conn.transaction():
                # DB-side guards for this transaction only
                if role:
                    await conn.execute(f'SET LOCAL ROLE "{role}"')
                await conn.execute(
                    f"SET LOCAL statement_timeout = {int(statement_timeout_ms)}"
                )
                if read_only:
                    await conn.execute("SET LOCAL default_transaction_read_only = on")

                # Route to the correct tenant schema
                safe_schema = tenant_schema.replace('"', "").replace(";", "")
                await conn.execute(f'SET LOCAL search_path = "{safe_schema}", public')

                # Prepare & execute single SELECT
                stmt = await conn.prepare(sql)
                records = await stmt.fetch()
                columns = [a.name for a in stmt.get_attributes()]
                # Return rows as lists to match your current API
                rows = [list(r.values()) for r in records]

        return columns, rows


sql_executor = SqlExecutor()
