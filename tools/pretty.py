from datetime import datetime
from zoneinfo import ZoneInfo
import re

USER_TZ = ZoneInfo("Asia/Kolkata")  # or inject per-user later

_TS_FIELD_RE = re.compile(r"(?:_at|_date|_datetime|_time)$")

def _fmt_dt(val: str) -> str:
    # Accepts ISO8601 "2025-08-13T20:00:05.486701Z" or "...+00:00"
    try:
        # Normalize trailing Z
        s = val.replace("Z", "+00:00") if isinstance(val, str) else val
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=ZoneInfo("UTC"))
        local = dt.astimezone(USER_TZ)
        # Example: 13 Aug 2025, 01:30 PM IST
        return local.strftime("%d %b %Y, %I:%M %p %Z")
    except Exception:
        return val

def prettify_row(row: dict) -> dict:
    out = {}
    for k, v in row.items():
        if isinstance(v, str) and _TS_FIELD_RE.search(k):
            out[k] = _fmt_dt(v)
        else:
            out[k] = v
    return out

def preview_rows(raw, limit: int = 5):
    """
    Accepts:
      - dict → [dict]
      - list[dict] → first N
    Returns prettified list[dict] (dates rendered for humans).
    """
    if raw is None:
        return []
    if isinstance(raw, dict):
        return [prettify_row(raw)]
    if isinstance(raw, list):
        return [prettify_row(r) for r in raw[:limit] if isinstance(r, dict)]
    return []