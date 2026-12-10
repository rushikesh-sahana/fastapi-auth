from collections.abc import Sequence
from types import SimpleNamespace

import pytest
from httpx import AsyncClient

from app.api.dependencies import get_book_repository
from app.main import app
from app.repositories.book_repository import BookRepository


class FakeBook:
    def __init__(self, book_id: int, title: str, author_id: int, author_name: str) -> None:
        self.id = book_id
        self.title = title
        self.author_id = author_id
        self._author_name = author_name

    async def _load_author(self) -> SimpleNamespace:
        return SimpleNamespace(name=self._author_name)

    @property
    def awaitable_attrs(self) -> SimpleNamespace:
        return SimpleNamespace(author=self._load_author())


class FakeBookRepository(BookRepository):
    def __init__(self, books: Sequence[FakeBook]) -> None:
        self.books = books

    async def find_books_by(self, author_id: int) -> list[FakeBook]:
        return [book for book in self.books if book.author_id == author_id]


@pytest.mark.asyncio
async def test_post_books_returns_books_for_author(client: AsyncClient) -> None:
    repository = FakeBookRepository(
        [FakeBook(book_id=1, title="Example Book", author_id=7, author_name="Jane Doe")]
    )
    app.dependency_overrides[get_book_repository] = lambda: repository

    response = await client.post("/api/v1/books/7")

    assert response.status_code == 201
    assert response.json() == [
        {
            "id": 1,
            "title": "Example Book",
            "author_id": 7,
            "author_name": "Jane Doe",
        }
    ]


@pytest.mark.asyncio
async def test_post_books_returns_empty_books_for_author(client: AsyncClient) -> None:
    repository = FakeBookRepository(
        []
    )
    app.dependency_overrides[get_book_repository] = lambda: repository

    response = await client.post("/api/v1/books/7")

    assert response.status_code == 201

