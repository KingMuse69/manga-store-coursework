"""Доступ до даних покупців."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.models import Customer, Order

OPEN_ORDER_STATUSES = ("pending", "paid")


def get_by_id(session: Session, customer_id: int) -> Customer | None:
    return session.get(Customer, customer_id)


def list_active(session: Session, limit: int = 20, offset: int = 0) -> list[Customer]:
    """Активні покупці (soft delete: записи з deleted_at приховані)."""
    stmt = (
        select(Customer)
        .where(Customer.deleted_at.is_(None))
        .order_by(Customer.id)
        .limit(limit)
        .offset(offset)
    )
    return list(session.scalars(stmt))


def count_open_orders(session: Session, customer_id: int) -> int:
    stmt = select(func.count(Order.id)).where(
        Order.customer_id == customer_id,
        Order.status.in_(OPEN_ORDER_STATUSES),
    )
    return session.scalar(stmt) or 0
