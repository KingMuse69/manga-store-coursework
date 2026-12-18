"""Бізнес-логіка покупців."""
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.database import transaction
from src.exceptions import ConflictError, DuplicateEmailError, NotFoundError
from src.models import Customer
from src.repositories import customer_repository
from src.services.validators import validate_email, validate_full_name


def register_customer(session: Session, email: str, full_name: str) -> Customer:
    """Реєстрація покупця з перевіркою даних і унікальності email."""
    clean_email = validate_email(email)
    clean_name = validate_full_name(full_name)

    customer = Customer(email=clean_email, full_name=clean_name)
    try:
        with transaction(session):
            session.add(customer)
            session.flush()  # тут база перевіряє UNIQUE по email
    except IntegrityError as exc:
        raise DuplicateEmailError(
            f"Покупець з email {clean_email} вже існує"
        ) from exc
    return customer


def deactivate_customer(session: Session, customer_id: int) -> Customer:
    """М'яке видалення (soft delete): записуємо deleted_at, дані не стираємо.

    Не можна деактивувати покупця, у якого є незавершені замовлення.
    """
    with transaction(session):
        customer = customer_repository.get_by_id(session, customer_id)
        if customer is None:
            raise NotFoundError(f"Покупця {customer_id} не знайдено")
        if customer.deleted_at is not None:
            raise ConflictError(f"Покупця {customer_id} вже деактивовано")
        if customer_repository.count_open_orders(session, customer_id) > 0:
            raise ConflictError(
                f"У покупця {customer_id} є незавершені замовлення (pending/paid)"
            )
        now = datetime.now(timezone.utc)
        customer.deleted_at = now
        customer.updated_at = now
    return customer
