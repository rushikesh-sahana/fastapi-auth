from fastapi import APIRouter, Query, status

from app.api.dependencies import   PostServiceDep
from app.schemas.post_response import PostResponse

router = APIRouter(prefix="/posts", tags=["posts"])


# @router.post("", response_model=PostRead, status_code=status.HTTP_201_CREATED)
# async def create_post(data: PostCreate, service: PostServiceDep):
#     return await service.create_post(data)




@router.get("/{author_id}", response_model=list[PostResponse])
async def list_posts_by(author_id: int,post_service: PostServiceDep)-> list[PostResponse]:
    return await post_service.fetch_post_by_(author_id)





# @router.get("/{post_id}", response_model=PostRead)
# async def get_post(post_id: int, service: PostServiceDep):
#     return await service.get_post(post_id)
#
#
# @router.delete("/{post_id}", status_code=status.HTTP_204_NO_CONTENT)
# async def delete_post(post_id: int, service: PostServiceDep):
#     await service.delete_post(post_id)
