from fastapi import APIRouter
from mcp_client.mcp_pg import mcp_client

router = APIRouter()

@router.get("/mcp/tools")
async def mcp_tools():
    # reach into the underlying client to list tools
    client = mcp_client._client
    if not client:
        return {"status": "no-client"}
    tools = await client.list_tools()
    res = {"tools": [t.name for t in tools], "connected": bool(mcp_client._conn_id)}
    return res
