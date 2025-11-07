from pydantic import BaseModel, Field
from typing import List, Dict, Any

class QueryIn(BaseModel):
    query: str

class Suggestion(BaseModel):
    action_type: str
    action: str
    details: str

class QueryResult(BaseModel):
    columns: List[str] = Field(default_factory=list)
    # rows are tabular; each row is a list aligned to `columns`
    rows: List[List[Any]] = Field(default_factory=list)
    followup_actions: List[Suggestion] = Field(default_factory=list)
    # sample is a small preview of dict rows (already pretty-printed dates)
    sample: List[Dict[str, Any]] = Field(default_factory=list)
    total: int = 0

class QueryOut(BaseModel):
    reply: str
    data: QueryResult