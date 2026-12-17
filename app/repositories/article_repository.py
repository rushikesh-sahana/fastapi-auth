from abc import ABC, abstractmethod

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ArticleNotFoundError, ArticleVersionConflictError
from app.models.article import Article


class ArticleRepository(ABC):
    """Persistence contract for article editing."""

    @abstractmethod
    async def create(self, article: Article) -> Article: ...

    @abstractmethod
    async def update_if_version_matches(
        self,
        article_id: int,
        expected_version: int,
        title: str,
        content: str,
    ) -> Article: ...


class SqlAlchemyArticleRepository(ArticleRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, article: Article) -> Article:
        self._session.add(article)
        await self._session.commit()
        await self._session.refresh(article)
        return article

    async def update_if_version_matches(
        self,
        article_id: int,
        expected_version: int,
        title: str,
        content: str,
    ) -> Article:
        async with self._session.begin():
            result = await self._session.execute(
                update(Article)
                .where(
                    Article.id == article_id,
                    Article.version == expected_version,
                )
                .values(
                    title=title,
                    content=content,
                    version=Article.version + 1,
                )
                .returning(Article)
            )
            article = result.scalar_one_or_none()

            if article is None:
                article_exists = await self._session.scalar(
                    select(Article.id).where(Article.id == article_id)
                )
                if article_exists is None:
                    raise ArticleNotFoundError()
                raise ArticleVersionConflictError()

        return article
