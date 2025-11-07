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
    resources_started = []
    try:
        await DBPool.init()
        resources_started.append(DBPool)
        
        await sql_executor.init()
        resources_started.append(sql_executor)
        
        # await schema_loader.load()
        await message_repo.init()
        resources_started.append(message_repo)
        
        await mcp_client.start()
        resources_started.append(mcp_client)
        
        try:
            # IMPORTANT: we must yield here
            yield
        finally:
            # graceful shutdown in reverse order
            for resource in reversed(resources_started):
                try:
                    if hasattr(resource, 'stop'):
                        await resource.stop()
                    elif hasattr(resource, 'close'):
                        await resource.close()
                except Exception as cleanup_err:
                    print(f"Error cleaning up {resource.__class__.__name__}: {cleanup_err}")
    except Exception as e:
        print(f"Error during initialization: {e}")
        # Clean up any resources that were started
        for resource in reversed(resources_started):
            try:
                if hasattr(resource, 'stop'):
                    await resource.stop()
                elif hasattr(resource, 'close'):
                    await resource.close()
            except Exception as cleanup_err:
                print(f"Error cleaning up {resource.__class__.__name__}: {cleanup_err}")
        raise  # Re-raise the original exception
