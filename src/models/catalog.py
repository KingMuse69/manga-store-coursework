from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Column, Date, DateTime, ForeignKey, Integer, Numeric, String, Table, Text, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.models.base import Base

# Таблиця зв'язку "серія <-> жанр" (багато до багатьох)
series_genres = Table(
    "series_genres",
    Base.metadata,
    Column("series_id", ForeignKey("manga_series.id", ondelete="CASCADE"), primary_key=True),
    Column("genre_id", ForeignKey("genres.id", ondelete="CASCADE"), primary_key=True),
)


class Author(Base):
    __tablename__ = "authors"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)


class Publisher(Base):
    __tablename__ = "publishers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150), unique=True)


class Genre(Base):
    __tablename__ = "genres"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)


class MangaSeries(Base):
    __tablename__ = "manga_series"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    author_id: Mapped[int] = mapped_column(ForeignKey("authors.id"))
    publisher_id: Mapped[int] = mapped_column(ForeignKey("publishers.id"))
    status: Mapped[str] = mapped_column(String(20), server_default="ongoing")
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    author: Mapped[Author] = relationship()
    publisher: Mapped[Publisher] = relationship()
    genres: Mapped[list[Genre]] = relationship(secondary=series_genres)
    volumes: Mapped[list["Volume"]] = relationship(back_populates="series")


class Volume(Base):
    """Том манґи: це і є товар, який продається."""

    __tablename__ = "volumes"

    id: Mapped[int] = mapped_column(primary_key=True)
    series_id: Mapped[int] = mapped_column(ForeignKey("manga_series.id"))
    volume_number: Mapped[int] = mapped_column(Integer)
    isbn: Mapped[str] = mapped_column(String(17), unique=True)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    stock: Mapped[int] = mapped_column(Integer, server_default="0")
    release_date: Mapped[date | None] = mapped_column(Date)
    # version_id_col: SQLAlchemy сам збільшує version при кожному UPDATE
    # і перевіряє його в WHERE (оптимістичне блокування)
    version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    series: Mapped[MangaSeries] = relationship(back_populates="volumes")

    __mapper_args__ = {"version_id_col": version}
