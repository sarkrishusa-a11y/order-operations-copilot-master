# tools/sanitizer.py
import re

DDL_DML_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|ALTER|DROP|TRUNCATE|CREATE|GRANT|REVOKE|COPY|CALL|DO)\b",
    re.I,
)
COMMENTS_RE = re.compile(r"(--|/\*)")
MULTI_STMT_RE = re.compile(r";")
TRAILING_SEM = re.compile(r";\s*$")

class SqlSanitizer:
    @staticmethod
    def validate(sql: str, row_limit: int = 200) -> str:
        if not isinstance(sql, str):
            raise ValueError("SQL must be a string.")
        s = sql.strip()

        # Only SELECT
        if not s[:6].upper().startswith("SELECT"):
            raise ValueError("Only SELECT statements are allowed.")

        # No comments
        if COMMENTS_RE.search(s):
            raise ValueError("Comments are not allowed in SQL.")

        # No multiple statements
        s = TRAILING_SEM.sub("", s)
        if ";" in s:
            raise ValueError("Multiple statements are not allowed.")

        # No DDL/DML
        if DDL_DML_RE.search(s):
            raise ValueError("Only read-only SELECT queries are allowed.")

        # Ensure LIMIT and cap it
        if re.search(r"\bLIMIT\b\s+\d+", s, re.I):

            def _cap(m):
                n = int(m.group(0).split()[1])
                return f"LIMIT {min(n, row_limit)}"

            s = re.sub(
                r"(?i)LIMIT\s+(\d+)",
                lambda m: f"LIMIT {min(int(m.group(1)), row_limit)}",
                s,
            )
        else:
            s = f"{s} LIMIT {row_limit}"

        return s
