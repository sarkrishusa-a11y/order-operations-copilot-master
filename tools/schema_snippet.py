# tools/schema_snippet.py
from typing import List, Dict, Any
from mcp_client.mcp_pg import mcp_client

async def build_schema_snippet(tenant_schema: str, tables: List[str]) -> str:
    lines = ["Tables:"]
    for t in tables:
        # One fetch per table; returns the full table doc
        # Compatible with both {"table": {...}} and flat {...}
        raw = await mcp_client.get_table_info(tenant_schema, t) \
              if hasattr(mcp_client, "get_table_info") \
              else await mcp_client.get_table_details(tenant_schema, t)
        info: Dict[str, Any] = raw.get("table") if isinstance(raw, dict) and "table" in raw else raw

        # --- Columns line: "schema.table(col1 type!, col2 type, ...)" ---
        cols = info.get("columns", []) or []
        col_sigs = []
        for c in cols:
            name = c.get("name")
            typ  = c.get("type") or c.get("data_type") or ""
            # keep a simple "!" for NOT NULL, inline without helper
            sig = f"{name} {typ}".strip()
            if c.get("nullable") is False:
                sig += "!"
            col_sigs.append(sig)
        lines.append(f"{tenant_schema}.{t}({', '.join(col_sigs)})")

        # --- Constraints: PK + FK ---
        cons = info.get("constraints", {}) or {}

        # Normalize primary keys to a list of dicts/strings
        pk_items = cons.get("primary_keys") or cons.get("primary_key") or cons.get("pk") or []
        if isinstance(pk_items, dict):          # <-- handle single-object shape
            pk_items = [pk_items]
        elif isinstance(pk_items, (str, bytes)):
            pk_items = [pk_items]

        pk_cols: List[str] = []
        for item in pk_items:
            if isinstance(item, dict):
                cols_list = item.get("columns")
                if isinstance(cols_list, list):
                    pk_cols.extend([c for c in cols_list if c])
                elif isinstance(cols_list, (str, bytes)):
                    pk_cols.append(cols_list)
                else:
                    # fallback if server uses {"column":"id"}
                    col = item.get("column")
                    if col:
                        pk_cols.append(col)
            elif isinstance(item, (str, bytes)):
                pk_cols.append(item)

        if pk_cols:
            lines.append(f"  PK: ({', '.join(pk_cols)})")

        # Foreign keys (unchanged, but shown for context)
        for fk in cons.get("foreign_keys") or []:
            src_cols = fk.get("columns") or fk.get("src_columns") \
                    or ([fk.get("column")] if fk.get("column") else [])
            ref_schema = fk.get("referenced_schema") or fk.get("tgt_schema")
            ref_table  = fk.get("referenced_table")  or fk.get("tgt_table")
            ref_cols   = fk.get("referenced_columns") or fk.get("tgt_columns") \
                        or ([fk.get("references_column")] if fk.get("references_column") else [])
            if ref_table and src_cols and ref_cols:
                ref_qual = f"{ref_schema}.{ref_table}" if ref_schema else ref_table
                lines.append(f"  FK: {t}.({', '.join(src_cols)}) -> {ref_qual}.({', '.join(ref_cols)})")

    return "\n".join(lines)