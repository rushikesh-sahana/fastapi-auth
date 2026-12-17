from fastapi import APIRouter, status

from app.api.dependencies import ArticleServiceDep
from app.schemas.article import ArticleCreate, ArticleRead, ArticleUpdate

router = APIRouter(prefix="/articles", tags=["Articles"])


@router.post("", response_model=ArticleRead, status_code=status.HTTP_201_CREATED)
async def create_article(
    payload: ArticleCreate,
    article_service: ArticleServiceDep,
) -> ArticleRead:
    article = await article_service.create_article(payload)
    return ArticleRead.model_validate(article)


@router.put("/{article_id}", response_model=ArticleRead)
async def update_article(
    article_id: int,
    payload: ArticleUpdate,
    article_service: ArticleServiceDep,
) -> ArticleRead:
    article = await article_service.update_article(article_id, payload)
    return ArticleRead.model_validate(article)
