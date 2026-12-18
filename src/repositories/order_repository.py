"""Доступ до даних замовлень."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from src.models import Customer, Order, OrderItem


def get_by_id(session: Session, order_id: int) -> Order | None:
    """Замовлення разом із позиціями (populate_existing: завжди свіжі дані з бази)."""
    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.items).selectinload(OrderItem.volume))
        .execution_options(populate_existing=True)
    )
    return session.scalars(stmt).first()


def list_by_status(
    session: Session, status: str, limit: int = 20, offset: int = 0
) -> list[dict]:
    """Простий запит 3: замовлення з певним статусом разом з іменем покупця."""
    stmt = (
        select(
            Order.id,
            Order.status,
            Order.total_amount,
            Order.created_at,
            Customer.full_name.label("customer_name"),
            Customer.email.label("customer_email"),
        )
        .join(Customer, Customer.id == Order.customer_id)
        .where(Order.status == status)
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(limit)
        .offset(offset)
    )
    return [dict(row) for row in session.execute(stmt).mappings()]
