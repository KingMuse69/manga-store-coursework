"""Складні аналітичні запити.

У виручку входять лише оплачені та відправлені замовлення
(скасовані та ті, що чекають оплати, не враховуються).
"""
from decimal import Decimal

from sqlalchemy import case, extract, func, select
from sqlalchemy.orm import Session

from src.models import (
    Customer, Genre, MangaSeries, Order, OrderItem, Volume, series_genres,
)

REVENUE_STATUSES = ("paid", "shipped")


def top_volumes_per_genre(session: Session, top_n: int = 3) -> list[dict]:
    """Запит 1: топ-N томів за виручкою в кожному жанрі.

    Використовує: CTE, віконну функцію ROW_NUMBER, GROUP BY, 5 JOIN.
    """
    revenue = func.sum(OrderItem.quantity * OrderItem.unit_price)

    ranked = (
        select(
            Genre.name.label("genre"),
            Volume.id.label("volume_id"),
            MangaSeries.title.label("series_title"),
            Volume.volume_number.label("volume_number"),
            func.sum(OrderItem.quantity).label("units_sold"),
            revenue.label("revenue"),
            func.row_number()
            .over(partition_by=Genre.id, order_by=(revenue.desc(), Volume.id))
            .label("rank_in_genre"),
        )
        .select_from(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .join(Volume, Volume.id == OrderItem.volume_id)
        .join(MangaSeries, MangaSeries.id == Volume.series_id)
        .join(series_genres, series_genres.c.series_id == MangaSeries.id)
        .join(Genre, Genre.id == series_genres.c.genre_id)
        .where(Order.status.in_(REVENUE_STATUSES))
        .group_by(Genre.id, Genre.name, Volume.id, MangaSeries.title, Volume.volume_number)
        .cte("ranked")
    )

    stmt = (
        select(ranked)
        .where(ranked.c.rank_in_genre <= top_n)
        .order_by(ranked.c.genre, ranked.c.rank_in_genre)
    )
    return [dict(row) for row in session.execute(stmt).mappings()]


def monthly_revenue_by_genre(
    session: Session, min_revenue: Decimal = Decimal("0")
) -> list[dict]:
    """Запит 2: щомісячна виручка за жанрами.

    Використовує: DATE_TRUNC, COUNT(DISTINCT), SUM, GROUP BY + HAVING, 5 JOIN.
    Якщо серія належить кільком жанрам, її виручка рахується в кожному з них.
    """
    month = func.date_trunc("month", Order.created_at)
    revenue = func.sum(OrderItem.quantity * OrderItem.unit_price)

    stmt = (
        select(
            Genre.name.label("genre"),
            month.label("month"),
            func.count(func.distinct(Order.id)).label("order_count"),
            revenue.label("total_revenue"),
        )
        .select_from(Order)
        .join(OrderItem, OrderItem.order_id == Order.id)
        .join(Volume, Volume.id == OrderItem.volume_id)
        .join(series_genres, series_genres.c.series_id == Volume.series_id)
        .join(Genre, Genre.id == series_genres.c.genre_id)
        .where(Order.status.in_(REVENUE_STATUSES))
        .group_by(Genre.name, month)
        .having(revenue > min_revenue)
        .order_by(month.desc(), revenue.desc(), Genre.name)
    )
    return [dict(row) for row in session.execute(stmt).mappings()]


def customer_lifetime_value(
    session: Session, min_spent: Decimal = Decimal("0")
) -> list[dict]:
    """Запит 3: цінність покупців (LTV) і їхній рівень.

    Використовує: CTE, AVG/MIN/MAX/SUM/COUNT, CASE, EXTRACT.
    Рівень: VIP (5+ замовлень), Regular (3-4), Occasional (менше 3).
    """
    stats = (
        select(
            Customer.id.label("customer_id"),
            Customer.full_name.label("full_name"),
            func.count(Order.id).label("order_count"),
            func.sum(Order.total_amount).label("total_spent"),
            func.avg(Order.total_amount).label("avg_order_value"),
            func.min(Order.created_at).label("first_order"),
            func.max(Order.created_at).label("last_order"),
        )
        .join(Order, Order.customer_id == Customer.id)
        .where(Order.status.in_(REVENUE_STATUSES))
        .group_by(Customer.id, Customer.full_name)
        .cte("customer_stats")
    )

    tier = case(
        (stats.c.order_count >= 5, "VIP"),
        (stats.c.order_count >= 3, "Regular"),
        else_="Occasional",
    )

    stmt = (
        select(
            stats.c.customer_id,
            stats.c.full_name,
            stats.c.order_count,
            stats.c.total_spent,
            func.round(stats.c.avg_order_value, 2).label("avg_order_value"),
            extract("day", stats.c.last_order - stats.c.first_order).label("lifetime_days"),
            tier.label("customer_tier"),
        )
        .where(stats.c.total_spent > min_spent)
        .order_by(stats.c.total_spent.desc(), stats.c.customer_id)
    )
    return [dict(row) for row in session.execute(stmt).mappings()]
