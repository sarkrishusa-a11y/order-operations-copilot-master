from fastapi import APIRouter, HTTPException, Depends
from models.execute import ExecuteIn
from services.email_service import EmailService
from services.comment_service import CommentService
from tools.dependencies import get_user_session

router = APIRouter()
email_svc   = EmailService()
comment_svc = CommentService()

@router.post("/api/execute")
async def execute_action(
    body: ExecuteIn,
    ctx = Depends(get_user_session)
):
    user_id, session_id = ctx
    # Dispatch based on discriminated union
    if body.action_type == "email":
        result = await email_svc.send_email(body.recipient, body.subject, body.body)
        return {"status":"email_sent", "result": result}

    if body.action_type == "comment":
        await comment_svc.add_comment(
            comment=body.comment,
            commentable_type=body.commentable_type,
            commentable_id=body.commentable_id
        )
        return {"status":"comment_added"}

    raise HTTPException(status_code=400, detail="Unsupported action_type")
