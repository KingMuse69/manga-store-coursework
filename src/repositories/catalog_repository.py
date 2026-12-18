"""Доступ до каталогу: серії та томи."""
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models import Author, MangaSeries, Volume

SORT_OPTIONS = {
    "price_asc": Volume.price.asc(),
    "price_desc": Volume.price.desc(),
    "number": Volume.volume_number.asc(),
}


def get_volumes_for_update(session: Session, volume_ids: list[int]) -> list[Volume]:
    """Читає томи з блокуванням рядків (SELECT ... FOR UPDATE).

    Поки транзакція не завершиться, інші транзакції не зможуть змінити ці томи.
    Сортування за id в усіх запитах запобігає взаємним блокуванням (deadlock).
    """
    stmt = (
        select(Volume)
        .where(Volume.id.in_(volume_ids))
        .order_by(Volume.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return list(session.scalars(stmt))


def list_volumes_by_series(
    session: Session,
    series_id: int,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    in_stock_only: bool = False,
    sort: str = "number",
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    """Простий запит 1: томи серії з фільтрами, сортуванням і пагінацією."""
    if sort not in SORT_OPTIONS:
        raise ValueError(f"Невідоме сортування: {sort}")

    stmt = (
        select(
            Volume.id,
            MangaSeries.title.label("series_title"),
            Volume.volume_number,
            Volume.isbn,
            Volume.price,
            Volume.stock,
        )
        .join(MangaSeries, MangaSeries.id == Volume.series_id)
        .where(Volume.series_id == series_id)
        .order_by(SORT_OPTIONS[sort], Volume.id)
        .limit(limit)
        .offset(offset)
    )
    if min_price is not None:
        stmt = stmt.where(Volume.price >= min_price)
    if max_price is not None:
        stmt = stmt.where(Volume.price <= max_price)
    if in_stock_only:
        stmt = stmt.where(Volume.stock > 0)
    return [dict(row) for row in session.execute(stmt).mappings()]


def _escape_like(text: str) -> str:
    """Екранує спецсимволи шаблону LIKE, щоб '%' і '_' шукались як звичайні символи."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_series(
    session: Session, text: str, limit: int = 20, offset: int = 0
) -> list[dict]:
    """Простий запит 2: пошук серій за частиною назви або імені автора."""
    pattern = f"%{_escape_like(text.strip())}%"
    stmt = (
        select(
            MangaSeries.id,
            MangaSeries.title,
            Author.name.label("author"),
            MangaSeries.status,
        )
        .join(Author, Author.id == MangaSeries.author_id)
        .where(
            MangaSeries.title.ilike(pattern, escape="\\")
            | Author.name.ilike(pattern, escape="\\")
        )
        .order_by(MangaSeries.title)
        .limit(limit)
        .offset(offset)
    )
    return [dict(row) for row in session.execute(stmt).mappings()]
