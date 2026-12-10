from fastapi import APIRouter

from app.api.v1.endpoints import auth, users, book_controller,post

api_v1_router = APIRouter()
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(book_controller.router)
api_v1_router.include_router(post.router)
