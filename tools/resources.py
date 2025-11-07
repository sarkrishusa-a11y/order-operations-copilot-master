from fastapi import FastAPI
from contextlib import asynccontextmanager
from tools.schema_loader import schema_loader
from db.pool import DBPool
from tools.sql_executor import sql_executor
from db.messages_repository import message_repo
from mcp_client.mcp_pg import mcp_client

@asynccontextmanager
async def initialize_all(app: FastAPI):
    # pool → executor → schema → messages
    try:
        await DBPool.init()
        await sql_executor.init()
        # await schema_loader.load()
        await message_repo.init()
        await mcp_client.start()
        try:
        # IMPORTANT: we must yield here
            yield
        finally:
            # graceful shutdown
            await mcp_client.stop()
            await sql_executor.close()
    except Exception as e:
        print(e)
