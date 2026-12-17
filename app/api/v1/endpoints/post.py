from fastapi import APIRouter

from app.api.dependencies import CurrentUser, PostLikeServiceDep, PostServiceDep
from app.schemas.post_like import PostLikeResponse
from app.schemas.post_response import PostResponse

router = APIRouter(prefix="/posts", tags=["posts"])
@router.get("/{author_id}", response_model=list[PostResponse])
async def list_posts_by(author_id: int, post_service: PostServiceDep) -> list[PostResponse]:
    return await post_service.fetch_post_by_(author_id)


@router.put("/{post_id}/like", response_model=PostLikeResponse)
async def like_post(
    post_id: int,
    current_user: CurrentUser,
    post_like_service: PostLikeServiceDep,
) -> PostLikeResponse:
    return await post_like_service.like_post(post_id, current_user.id)


@router.delete("/{post_id}/like", response_model=PostLikeResponse)
async def unlike_post(
    post_id: int,
    current_user: CurrentUser,
    post_like_service: PostLikeServiceDep,
) -> PostLikeResponse:
    return await post_like_service.unlike_post(post_id, current_user.id)
