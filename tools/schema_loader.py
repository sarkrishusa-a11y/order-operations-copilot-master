import time
import asyncio
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from db.pool import DBPool

DEFAULT_TTL_SECONDS = 300  # 5 minutes

@dataclass
class Column:
    name: str
    data_type: str
    is_nullable: bool

@dataclass
class ForeignKey:
    src_table: str
    src_column: str
    tgt_table: str
    tgt_column: str
    constraint_name: str

@dataclass
class TableMeta:
    columns: List[Column] = field(default_factory=list)
    primary_key: List[str] = field(default_factory=list)
    foreign_keys: List[ForeignKey] = field(default_factory=list)

class SchemaLoader:
    """
    Cached per-tenant schema metadata:
      schema -> ( {table -> TableMeta}, expires_at )
    """
    def __init__(self, ttl_seconds: int = DEFAULT_TTL_SECONDS):
        self._by_schema: Dict[str, Tuple[Dict[str, TableMeta], float]] = {}
        self._locks: Dict[str, asyncio.Lock] = {}
        self._ttl = ttl_seconds

    def _is_fresh(self, schema: str) -> bool:
        item = self._by_schema.get(schema)
        return bool(item and item[1] > time.time())

    def _set_cache(self, schema: str, meta: Dict[str, TableMeta]) -> None:
        self._by_schema[schema] = (meta, time.time() + self._ttl)

    def invalidate(self, schema: Optional[str] = None) -> None:
        if schema:
            self._by_schema.pop(schema, None)
        else:
            self._by_schema.clear()

    async def ensure_loaded(self, schema: str) -> None:
        if self._is_fresh(schema):
            return
        lock = self._locks.setdefault(schema, asyncio.Lock())
        async with lock:
            if self._is_fresh(schema):
                return

            pool = DBPool.get()
            async with pool.acquire() as conn:
                meta: Dict[str, TableMeta] = {}

                # 1) Columns (name, type, nullability)
                cols = await conn.fetch(
                    """
                    SELECT table_name, column_name, data_type, is_nullable
                    FROM information_schema.columns
                    WHERE table_schema = $1
                    ORDER BY table_name, ordinal_position
                    """,
                    schema,
                )
                for r in cols:
                    t = r["table_name"]
                    meta.setdefault(t, TableMeta())
                    meta[t].columns.append(
                        Column(
                            name=r["column_name"],
                            data_type=r["data_type"],
                            is_nullable=(r["is_nullable"] == "YES"),
                        )
                    )

                # 2) Primary keys
                pks = await conn.fetch(
                    """
                    SELECT kcu.table_name, kcu.column_name
                    FROM information_schema.table_constraints tc
                    JOIN information_schema.key_column_usage kcu
                      ON tc.constraint_name = kcu.constraint_name
                     AND tc.table_schema = kcu.table_schema
                    WHERE tc.table_schema = $1
                      AND tc.constraint_type = 'PRIMARY KEY'
                    ORDER BY kcu.table_name, kcu.ordinal_position
                    """,
                    schema,
                )
                for r in pks:
                    t = r["table_name"]
                    meta.setdefault(t, TableMeta())
                    meta[t].primary_key.append(r["column_name"])

                # 3) Foreign keys (src -> tgt)
                fks = await conn.fetch(
                    """
                    SELECT
                        tc.constraint_name,
                        kcu.table_name        AS src_table,
                        kcu.column_name       AS src_column,
                        ccu.table_name        AS tgt_table,
                        ccu.column_name       AS tgt_column
                    FROM information_schema.table_constraints tc
                    JOIN information_schema.key_column_usage kcu
                      ON tc.constraint_name = kcu.constraint_name
                     AND tc.table_schema = kcu.table_schema
                    JOIN information_schema.constraint_column_usage ccu
                      ON ccu.constraint_name = tc.constraint_name
                     AND ccu.table_schema = tc.table_schema
                    WHERE tc.table_schema = $1
                      AND tc.constraint_type = 'FOREIGN KEY'
                    ORDER BY src_table, kcu.ordinal_position
                    """,
                    schema,
                )
                for r in fks:
                    src = r["src_table"]
                    meta.setdefault(src, TableMeta())
                    meta[src].foreign_keys.append(
                        ForeignKey(
                            src_table=r["src_table"],
                            src_column=r["src_column"],
                            tgt_table=r["tgt_table"],
                            tgt_column=r["tgt_column"],
                            constraint_name=r["constraint_name"],
                        )
                    )

                self._set_cache(schema, meta)

    async def get_table_names(self, schema: str) -> List[str]:
        await self.ensure_loaded(schema)
        meta = self._by_schema.get(schema, ({}, 0))[0]
        return list(meta.keys())

    def get_tables(self, schema: str, tables: Optional[List[str]] = None) -> Dict[str, TableMeta]:
        meta = self._by_schema.get(schema, ({}, 0))[0]
        if not meta:
            return {}
        if not tables:
            return meta
        return {t: meta[t] for t in tables if t in meta}

    def get_snippet(self, schema: str, tables: Optional[List[str]] = None, include_keys: bool = True) -> str:
        """
        Human-readable snippet:
          schema.table(col1 type [!], col2 type, ...)
          PK: (col_a, col_b)
          FK: table.col -> other_table.col
        '!' marks NOT NULL
        """
        meta = self.get_tables(schema, tables)
        if not meta:
            return "Tables:\n"
        lines: List[str] = ["Tables:"]
        for t, tm in meta.items():
            cols = []
            for c in tm.columns:
                nn = "!" if not c.is_nullable else ""
                # keep types short; you can expand with character_maximum_length if you want
                cols.append(f"{c.name} {c.data_type}{nn}")
            lines.append(f"{schema}.{t}({', '.join(cols)})")
            if include_keys and tm.primary_key:
                lines.append(f"  PK: ({', '.join(tm.primary_key)})")
            if include_keys and tm.foreign_keys:
                for fk in tm.foreign_keys:
                    lines.append(f"  FK: {t}.{fk.src_column} -> {fk.tgt_table}.{fk.tgt_column}")
        return "\n".join(lines)

schema_loader = SchemaLoader()