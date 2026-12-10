from abc import ABC, abstractmethod

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.book import Book


class BookRepository(ABC):
    """Abstraction the service layer depends on (Dependency Inversion)."""

    @abstractmethod
    async def find_books_by(self, author_id:int) -> list[Book] | None: ...


class SqlAlchemyBookRepository(BookRepository):

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_books_by(self, author_id: int) -> list[Book] | None:
      books = await self._session.execute(
          select(Book).options(joinedload(Book.author)).where(Book.author_id == author_id)
      )
      return list(books.scalars())



