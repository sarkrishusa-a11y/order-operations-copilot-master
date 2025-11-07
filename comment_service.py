from models.comment import CommentType

class CommentService:
  async def add_comment(
        self,
        comment: str,
        commentable_type: CommentType,
        commentable_id: int
    ) -> None:
    """ 
    Persist a new comment for any domain object.
    """
    print(f"Adding comment to {commentable_type} with comment id {commentable_id}: {comment}")