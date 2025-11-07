from pydantic import BaseModel
from typing import List, Literal, Any

class PoStatusIn(BaseModel):
    po_id: int

class Suggestion(BaseModel):
    action_type: Literal['email_vendor','email_customer','add_comment']
    title: str
    details: str

class PoStatusOut(BaseModel):
    record: dict[str, Any]
    suggestions: List[Suggestion]

class FollowupActionIn(BaseModel):
    action_type: Literal["comment", "email", "analyze"]
    title:       str
    details:     str

class FollowupActionOut(BaseModel):
    status: str
    result: Any = None
