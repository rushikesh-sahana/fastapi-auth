from pydantic import BaseModel


class PostLikeResponse(BaseModel):
    post_id: int
    liked: bool
    like_count: int
