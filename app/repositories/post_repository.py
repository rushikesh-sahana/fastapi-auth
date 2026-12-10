from abc import ABC, abstractmethod

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.post import Post


class PostRepository(ABC):
    """Abstraction the service layer depends on (Dependency Inversion)."""

    @abstractmethod
    async def find_post_by(self, author_id: int) -> list[Post] | None: ...


class SqlAlchemyPostRepository(PostRepository):

    def __init__(self, session: AsyncSession) -> None:
        self._session = session



    async def find_post_by(self, author_id: int) -> list[Post] | None:
        posts = await self._session.execute(
            select(Post).options(joinedload(Post.author)).where(Post.author_id == author_id)
        )
        return list(posts.scalars())