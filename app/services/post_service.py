from app.repositories.post_repository import PostRepository
from app.schemas.post_response import PostResponse


class PostService:

    def __init__(
            self,
            post_repository: PostRepository
    ) -> None:
        self._post_repository = post_repository

    async def fetch_post_by_(self, auther_id: int) -> list[PostResponse]:
        posts = await self._post_repository.find_post_by(auther_id)
        responses = []

        for post in posts:
            author = await post.awaitable_attrs.author

            responses.append(
                PostResponse(
                    post_id=post.id,
                    title=post.title,
                    content=post.content,
                    user_id=post.author_id,
                    user_name=author.full_name
                )
            )

        return responses