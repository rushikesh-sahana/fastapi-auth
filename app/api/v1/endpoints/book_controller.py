from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.api.dependencies import get_book_repository
from app.repositories.book_repository import BookRepository
from app.schemas.book import BookRead

router = APIRouter(prefix="/books", tags=["BOOKS"])


@router.post("/{author_id}", response_model=list[BookRead], status_code=status.HTTP_201_CREATED)
async def fetch_books_auther(
    author_id: int,
    book_repository: Annotated[BookRepository, Depends(get_book_repository)],
) -> list[BookRead]:
    books = await book_repository.find_books_by(author_id)
    print(books)
    results = []
    for book in books:
        author = await book.awaitable_attrs.author
        results.append(
            BookRead(
                id=book.id,
                title=book.title,
                author_id=book.author_id,
                author_name=author.name,
            )
        )
    return results
