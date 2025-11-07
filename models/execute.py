from pydantic import BaseModel, Field
from typing import Literal, Union

class SendEmailIn(BaseModel):
    action_type: Literal["email"] = "email"
    recipient:   str
    subject:     str
    body:        str

class AddCommentIn(BaseModel):
    action_type:      Literal["comment"] = "comment"
    commentable_type: Literal["ORDER","ITEM","SKU","SHIPMENT","TRACKING"]
    commentable_id:   int
    comment:          str

ExecuteIn = Union[SendEmailIn, AddCommentIn]