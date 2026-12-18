from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier

import pytest
from sqlalchemy import func, select

from factories import create_customer, create_series, create_volume
from src.exceptions import InsufficientStockError, NotFoundError, ValidationError
from src.models import Order, OrderItem, Volume
from src.services import customer_service, order_service


def count_rows(session, model):
    return session.scalar(select(func.count()).select_from(model))


def test_create_order_with_items_updates_stock_and_returns_full_order(session):
    customer = create_customer(session)
    series = create_series(session)
    vol1 = create_volume(session, series, number=1, price="10.00", stock=5)
    vol2 = create_volume(session, series, number=2, price="15.50", stock=3)

    order = order_service.place_order(
        session,
        customer.id,
        [{"volume_id": vol1.id, "quantity": 2}, {"volume_id": vol2.id, "quantity": 1}],
    )

    assert order.id is not None
    assert order.status == "pending"
    assert order.customer.id == customer.id
    assert len(order.items) == 2
    assert order.total_amount == Decimal("35.50")
    assert {item.volume.volume_number for item in order.items} == {1, 2}
    assert order.items[0].unit_price in (Decimal("10.00"), Decimal("15.50"))

    session.expire_all()
    assert session.get(Volume, vol1.id).stock == 3
    assert session.get(Volume, vol2.id).stock == 2


def test_unit_price_is_frozen_at_purchase_time(session):
    customer = create_customer(session)
    volume = create_volume(session, price="10.00", stock=5)
    order = order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 1}])

    volume.price = Decimal("99.00")
    session.commit()

    session.expire_all()
    item = session.scalars(select(OrderItem).where(OrderItem.order_id == order.id)).one()
    assert item.unit_price == Decimal("10.00")


def test_insufficient_stock_rolls_back_everything(session):
    customer = create_customer(session)
    series = create_series(session)
    enough = create_volume(session, series, number=1, stock=10)
    scarce = create_volume(session, series, number=2, stock=1)

    with pytest.raises(InsufficientStockError):
        order_service.place_order(
            session,
            customer.id,
            [{"volume_id": enough.id, "quantity": 2}, {"volume_id": scarce.id, "quantity": 5}],
        )

    session.expire_all()
    assert count_rows(session, Order) == 0
    assert count_rows(session, OrderItem) == 0
    # склад першого товару теж не змінився (часткових змін немає)
    assert session.get(Volume, enough.id).stock == 10
    assert session.get(Volume, scarce.id).stock == 1


def test_unknown_volume_is_rejected(session):
    customer = create_customer(session)
    with pytest.raises(NotFoundError):
        order_service.place_order(session, customer.id, [{"volume_id": 9999, "quantity": 1}])
    assert count_rows(session, Order) == 0


def test_unknown_customer_is_rejected(session):
    volume = create_volume(session)
    with pytest.raises(NotFoundError):
        order_service.place_order(session, 9999, [{"volume_id": volume.id, "quantity": 1}])
    session.expire_all()
    assert session.get(Volume, volume.id).stock == 10


def test_deactivated_customer_cannot_place_order(session):
    customer = create_customer(session)
    volume = create_volume(session)
    customer_service.deactivate_customer(session, customer.id)

    with pytest.raises(NotFoundError):
        order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 1}])


@pytest.mark.parametrize(
    "items",
    [[], [{"volume_id": 1, "quantity": 0}], [{"volume_id": 1, "quantity": 1}, {"volume_id": 1, "quantity": 1}]],
)
def test_invalid_items_raise_validation_error(session, items):
    customer = create_customer(session)
    with pytest.raises(ValidationError):
        order_service.place_order(session, customer.id, items)
    assert count_rows(session, Order) == 0


def test_two_buyers_cannot_take_the_last_copy(session_factory, session):
    """Два покупці одночасно беруть останній том: успішним буде лише один."""
    customer_a = create_customer(session)
    customer_b = create_customer(session)
    volume = create_volume(session, stock=1)
    barrier = Barrier(2)

    def buy(customer_id):
        with session_factory() as worker_session:
            barrier.wait()  # обидва потоки стартують одночасно
            try:
                order_service.place_order(
                    worker_session, customer_id, [{"volume_id": volume.id, "quantity": 1}]
                )
                return "ok"
            except InsufficientStockError:
                return "no_stock"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(buy, [customer_a.id, customer_b.id]))

    assert sorted(results) == ["no_stock", "ok"]
    session.expire_all()
    assert session.get(Volume, volume.id).stock == 0
    assert count_rows(session, Order) == 1
