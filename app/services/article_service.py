from app.models.article import Article
from app.repositories.article_repository import ArticleRepository
from app.schemas.article import ArticleCreate, ArticleUpdate


class ArticleService:
    """Coordinates article use cases independently of the database."""

    def __init__(self, article_repository: ArticleRepository) -> None:
        self._article_repository = article_repository

    async def create_article(self, payload: ArticleCreate) -> Article:
        article = Article(title=payload.title, content=payload.content, version=1)
        return await self._article_repository.create(article)

    async def update_article(
        self,
        article_id: int,
        payload: ArticleUpdate,
    ) -> Article:
        return await self._article_repository.update_if_version_matches(
            article_id=article_id,
            expected_version=payload.expected_version,
            title=payload.title,
            content=payload.content,
        )
