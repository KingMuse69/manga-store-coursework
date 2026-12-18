"""Допоміжні функції для створення тестових даних."""
import itertools
from datetime import datetime
from decimal import Decimal

from sqlalchemy import update

from src.models import (
    Author, Customer, Genre, MangaSeries, Order, Publisher, Volume,
)

_counter = itertools.count(1)


def create_customer(session, email=None, full_name="Test Customer") -> Customer:
    n = next(_counter)
    customer = Customer(email=email or f"user{n}@example.com", full_name=full_name)
    session.add(customer)
    session.commit()
    return customer


def get_or_create_genre(session, name: str) -> Genre:
    genre = session.query(Genre).filter_by(name=name).first()
    if genre is None:
        genre = Genre(name=name)
        session.add(genre)
        session.flush()
    return genre


def create_series(session, title=None, author_name=None, genres=("Action",)) -> MangaSeries:
    n = next(_counter)
    author = Author(name=author_name or f"Author {n}")
    publisher = Publisher(name=f"Publisher {n}")
    series = MangaSeries(
        title=title or f"Series {n}",
        author=author,
        publisher=publisher,
        genres=[get_or_create_genre(session, name) for name in genres],
    )
    session.add(series)
    session.commit()
    return series


def create_volume(
    session, series=None, number=1, price="10.00", stock=10
) -> Volume:
    n = next(_counter)
    if series is None:
        series = create_series(session)
    volume = Volume(
        series_id=series.id,
        volume_number=number,
        isbn=f"978-1-00-{n:06d}-0",
        price=Decimal(price),
        stock=stock,
    )
    session.add(volume)
    session.commit()
    return volume


def set_order_date(session, order_id: int, created_at: datetime) -> None:
    session.execute(update(Order).where(Order.id == order_id).values(created_at=created_at))
    session.commit()
