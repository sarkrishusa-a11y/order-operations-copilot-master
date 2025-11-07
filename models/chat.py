from pydantic import BaseModel
from typing import Any, Dict, Optional

class ChatIn(BaseModel):
    query: str

class ChatOut(BaseModel):
    reply: str
    data: Optional[Dict[str, Any]] = None