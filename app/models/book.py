import select
from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.author import Author


class Book(Base):
    __tablename__ = "books"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str]

    # Foreign key lives on the "many" side
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))

    # MANY books -> ONE author (this is the "many-to-one" side)
    author: Mapped["Author"] = relationship(lazy='select')
