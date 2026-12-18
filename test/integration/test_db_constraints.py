"""Перевіряємо, що саму базу не обдурити: обмеження працюють навіть без коду додатку."""
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from factories import create_customer, create_series, create_volume
from src.models import Customer, Order, OrderItem, Publisher, Volume


def expect_integrity_error(session, *objects):
    with pytest.raises(IntegrityError):
        session.add_all(objects)
        session.commit()
    session.rollback()


def test_negative_stock_is_rejected(session):
    series = create_series(session)
    expect_integrity_error(
        session,
        Volume(series_id=series.id, volume_number=1, isbn="978-1-00-999991-0", price=Decimal("5"), stock=-1),
    )


def test_negative_price_is_rejected(session):
    series = create_series(session)
    expect_integrity_error(
        session,
        Volume(series_id=series.id, volume_number=1, isbn="978-1-00-999992-0", price=Decimal("-1"), stock=1),
    )


def test_duplicate_isbn_is_rejected(session):
    volume = create_volume(session)
    series = create_series(session)
    expect_integrity_error(
        session,
        Volume(series_id=series.id, volume_number=1, isbn=volume.isbn, price=Decimal("5"), stock=1),
    )


def test_unknown_order_status_is_rejected(session):
    customer = create_customer(session)
    expect_integrity_error(session, Order(customer_id=customer.id, status="teleported"))


def test_zero_quantity_is_rejected(session):
    customer = create_customer(session)
    volume = create_volume(session)
    order = Order(customer_id=customer.id)
    session.add(order)
    session.commit()
    expect_integrity_error(
        session, OrderItem(order_id=order.id, volume_id=volume.id, quantity=0, unit_price=Decimal("1"))
    )


def test_email_without_at_sign_is_rejected(session):
    expect_integrity_error(session, Customer(email="broken.example.com", full_name="X"))


def test_foreign_key_blocks_deleting_publisher_with_series(session):
    series = create_series(session)
    with pytest.raises(IntegrityError):
        session.execute(text("DELETE FROM publishers WHERE id = :id"), {"id": series.publisher_id})
        session.commit()
    session.rollback()
    assert session.get(Publisher, series.publisher_id) is not None


def test_order_for_missing_customer_violates_foreign_key(session):
    expect_integrity_error(session, Order(customer_id=424242))
