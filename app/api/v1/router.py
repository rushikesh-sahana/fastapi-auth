from fastapi import APIRouter

from app.api.v1.endpoints import articles, auth, book_controller, post, users,globl_list_example,employee


api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(book_controller.router)
api_v1_router.include_router(post.router)
api_v1_router.include_router(articles.router)
api_v1_router.include_router(globl_list_example.router)
api_v1_router.include_router(employee.router)
