from app.repositories.post_like_repository import PostLikeRepository
from app.schemas.post_like import PostLikeResponse


class PostLikeService:
    """Coordinates like and unlike operations for authenticated users."""

    def __init__(self, post_like_repository: PostLikeRepository) -> None:
        self._post_like_repository = post_like_repository

    async def like_post(self, post_id: int, user_id: int) -> PostLikeResponse:
        like_count = await self._post_like_repository.like(post_id, user_id)
        return PostLikeResponse(post_id=post_id, liked=True, like_count=like_count)

    async def unlike_post(self, post_id: int, user_id: int) -> PostLikeResponse:
        like_count = await self._post_like_repository.unlike(post_id, user_id)
        return PostLikeResponse(post_id=post_id, liked=False, like_count=like_count)
