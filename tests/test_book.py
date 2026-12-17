import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.author import Author
from app.models.book import Book


@pytest.mark.asyncio
async def test_post_books_returns_books_for_author(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    author = Author(name="Jane Doe")
    db_session.add(author)
    await db_session.flush()
    author_id = author.id
    book = Book(title="Example Book", author_id=author_id)
    db_session.add(book)
    await db_session.flush()
    book_id = book.id

    response = await client.post(f"/api/v1/books/{author_id}")

    assert response.status_code == 201
    assert response.json() == [
        {
            "id": book_id,
            "title": "Example Book",
            "author_id": author_id,
            "author_name": "Jane Doe",
        }
    ]


@pytest.mark.asyncio
async def test_post_books_returns_empty_list_for_author(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    author = Author(name="Jane Doe")
    db_session.add(author)
    await db_session.flush()
    author_id = author.id

    response = await client.post(f"/api/v1/books/{author_id}")

    assert response.status_code == 201
    assert response.json() == []
