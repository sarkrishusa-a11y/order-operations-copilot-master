from config import settings
from tools.pretty import preview_rows
from typing import Optional, Dict, Any, List
from fastmcp import Client
import json

class PgMCPClient:
    def __init__(self, mcp_url: str):
        # mcp_url = 'http://localhost:8000/sse'
        if not mcp_url:
            raise RuntimeError("PG_MCP_URL is not set (e.g. http://localhost:8000/sse)")
        self._mcp_url = mcp_url
        self._client: Optional[Client] = None
        self._conn_id: Optional[str] = None

    async def start(self):
        # Open SSE session only; connect to DB lazily
        self._client = Client(self._mcp_url)
        await self._client.__aenter__()

    async def stop(self):
        try:
            if self._client:
                await self._client.__aexit__(None, None, None)
        finally:
            self._client = None
            self._conn_id = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.stop()

    async def _ensure_connected(self):
        if self._conn_id:
            return
        tools = await self._client.list_tools()
        connect_tool = next((t for t in tools if getattr(t, "name", None) == "connect"), None)
        if not connect_tool:
            raise RuntimeError("MCP server has no 'connect' tool")

        # Some servers have no input schema (empty payload OK). If present, you can pass DATABASE_URL.
        input_schema = getattr(connect_tool, "input_schema", None) or getattr(connect_tool, "inputSchema", None)
        props = (input_schema or {}).get("properties", {}) if isinstance(input_schema, dict) else {}

        payload: Dict[str, Any] = {}
        if any(k in props for k in ("url", "database_url", "dsn", "connection_string")) and settings.DATABASE_URL:
            key = next(k for k in ("url", "database_url", "dsn", "connection_string") if k in props)
            payload = {key: settings.DATABASE_URL}

        res = await self._client.call_tool("connect", payload)

        # Your server returns JSON in text content like: {"conn_id": "..."}
        conn_id = None
        if getattr(res, "content", None):
            for c in res.content:
                if getattr(c, "text", None):
                    parsed = json.loads(c.text)
                    if isinstance(parsed, dict):
                        conn_id = parsed.get("conn_id") or parsed.get("id") or parsed.get("connection_id")
                        if conn_id:
                            break
        if not conn_id:
            raise RuntimeError(f"'connect' did not return a connection id. Got: data={res.data!r} content={getattr(res, 'content', None)!r}")

        self._conn_id = conn_id

    # -------------------------
    # SCHEMA RESOURCES (server-supported)
    # -------------------------

    async def list_schemas(self) -> List[str]:
        """GET pgmcp://{conn_id}/schemas → parse schema names."""
        await self._ensure_connected()
        uri = f"pgmcp://{self._conn_id}/schemas"
        raw = await self._client.read_resource(uri)
        # Server returns JSON in .text, e.g. {"schema_list": [{"name":"public"}, {"name":"tenant_2"}]}
        text = raw[0].text
        data = json.loads(text)
        # Accept either {"schema_list": [...] } or {"schemas": [...] }
        listing = data.get("schema_list") or data.get("schemas") or []
        return [s["name"] for s in listing if isinstance(s, dict) and "name" in s]

    async def list_tables(self, schema: str) -> List[str]:
        """
        GET pgmcp://{conn_id}/schemas/{schema}
        → Your server returns {"schema_info": {"tables":[{"name":...}, ...], ...}}
        """
        await self._ensure_connected()
        uri = f"pgmcp://{self._conn_id}/schemas/{schema}"
        raw = await self._client.read_resource(uri)
        text = raw[0].text
        data = json.loads(text)

        tables = data["schema_info"]["tables"]  # matches your sample payload
        return [t["name"] for t in tables]

    async def get_table_details(self, schema: str, table: str) -> Dict[str, Any]:
        """
        GET pgmcp://{conn_id}/schemas/{schema}/tables/{table}
        → Returns a JSON doc with table details (columns, constraints, indexes, stats).
          The server code returns result[0]['table_details'] directly; some builds
          may wrap it (rare). We'll accept both with a tiny conditional.
        """
        await self._ensure_connected()
        uri = f"pgmcp://{self._conn_id}/schemas/{schema}/tables/{table}"
        raw = await self._client.read_resource(uri)
        text = raw[0].text
        data = json.loads(text)
        # If the server returns {"table_details": {...}}, unwrap; else assume it's already the details dict
        return data.get("table_details") if isinstance(data, dict) and "table_details" in data else data

    async def get_columns(self, schema: str, table: str) -> List[Dict[str, Any]]:
        """Columns from table details."""
        details = await self.get_table_details(schema, table)
        cols = details.get("columns", [])
        return cols if isinstance(cols, list) else []

    async def get_constraints(self, schema: str, table: str) -> Dict[str, Any]:
        """Constraints from table details (expect primary_key, foreign_keys, etc.)."""
        details = await self.get_table_details(schema, table)
        cons = details.get("constraints", {}) or {}
        return cons

    # -------------------------
    # QUERY (tool)
    # -------------------------

    async def pg_query(self, sql: str):
        """
        Call 'pg_query' and return the raw JSON payload from the MCP server,
        preserving shape:
        - list[dict] if multiple rows
        - dict if exactly one row
        """
        await self._ensure_connected()
        payload = {"query": sql, "conn_id": self._conn_id}
        res = await self._client.call_tool("pg_query", payload)

        parsed_items = []

        # 1) Prefer streamed content: multiple TextContent items, one JSON per item
        if getattr(res, "content", None):
            for c in res.content:
                text = getattr(c, "text", None)
                if not text:
                    continue
                try:
                    obj = json.loads(text)
                except Exception:
                    continue
                # If the server sometimes returns a JSON array chunk, flatten it
                if isinstance(obj, list):
                    parsed_items.extend(obj)
                else:
                    parsed_items.append(obj)

        if parsed_items:
            return parsed_items[0] if len(parsed_items) == 1 else parsed_items

        # 2) Fallbacks if server used res.data
        if isinstance(res.data, (dict, list)):
            return res.data
        if isinstance(res.data, str):
            try:
                return json.loads(res.data)
            except Exception:
                pass

        # 3) Nothing usable
        return None
    
    @staticmethod
    def _to_columns_rows(raw):
        if raw is None:
            return {"columns": [], "rows": []}
        if isinstance(raw, dict) and "columns" in raw and "rows" in raw:
            return raw
        if isinstance(raw, list) and raw and isinstance(raw[0], dict):
            cols = list(raw[0].keys())
            rows = [list(r.values()) for r in raw]
            return {"columns": cols, "rows": rows}
        if isinstance(raw, dict):
            cols = list(raw.keys())
            rows = [list(raw.values())]
            return {"columns": cols, "rows": rows}
        return {"columns": [], "rows": []}

    async def pg_query_columns_rows(self, sql: str) -> dict:
        """
        Returns a dict:
          {
            "columns": [...],
            "rows":    [...],
            "sample":  [ up to 5 prettified dicts ],
            "total":   int
          }
        """
        raw = await self.pg_query(sql)           # dict OR list[dict]
        sample = preview_rows(raw, limit=5)      # prettified for humans (dates in IST)
        shaped = self._to_columns_rows(raw)

        # total count from raw shape
        if isinstance(raw, list):
            total = len(raw)
        elif isinstance(raw, dict):
            total = 1
        else:
            total = 0

        shaped["sample"] = sample
        shaped["total"]  = total
        return shaped


mcp_client = PgMCPClient(settings.PG_MCP_URL)