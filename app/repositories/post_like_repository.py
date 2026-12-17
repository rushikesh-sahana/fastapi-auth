from abc import ABC, abstractmethod

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import PostNotFoundError
from app.models.post import Post
from app.models.post_like import PostLike


class PostLikeRepository(ABC):
    """Persistence contract for concurrency-safe post likes."""

    @abstractmethod
    async def like(self, post_id: int, user_id: int) -> int: ...

    @abstractmethod
    async def unlike(self, post_id: int, user_id: int) -> int: ...


class SqlAlchemyPostLikeRepository(PostLikeRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def like(self, post_id: int, user_id: int) -> int:
        try:
            await self._lock_post(post_id)
            existing_like = await self._session.get(PostLike, (post_id, user_id))

            if existing_like is None:
                self._session.add(PostLike(post_id=post_id, user_id=user_id))
                await self._session.flush()

            like_count = await self._count_likes(post_id)
            await self._session.commit()
            return like_count
        except Exception:
            await self._session.rollback()
            raise

    async def unlike(self, post_id: int, user_id: int) -> int:
        try:
            await self._lock_post(post_id)
            existing_like = await self._session.get(PostLike, (post_id, user_id))

            if existing_like is not None:
                await self._session.delete(existing_like)
                await self._session.flush()

            like_count = await self._count_likes(post_id)
            await self._session.commit()
            return like_count
        except Exception:
            await self._session.rollback()
            raise

    async def _lock_post(self, post_id: int) -> Post:
        post = await self._session.scalar(
            select(Post).where(Post.id == post_id).with_for_update()
        )
        if post is None:
            raise PostNotFoundError()
        return post

    async def _count_likes(self, post_id: int) -> int:
        count = await self._session.scalar(
            select(func.count())
            .select_from(PostLike)
            .where(PostLike.post_id == post_id)
        )
        return count or 0
