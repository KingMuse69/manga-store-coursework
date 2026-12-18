import pytest
from sqlalchemy import func, select

from factories import create_customer, create_volume
from src.exceptions import ConflictError, NotFoundError
from src.models import Customer, Order, OrderItem
from src.repositories import customer_repository
from src.services import customer_service, order_service


def test_soft_delete_hides_customer_but_keeps_data(session):
    customer = create_customer(session)
    other = create_customer(session)

    customer_service.deactivate_customer(session, customer.id)

    active_ids = [c.id for c in customer_repository.list_active(session)]
    assert active_ids == [other.id]

    session.expire_all()
    stored = session.get(Customer, customer.id)  # рядок у базі лишився
    assert stored is not None
    assert stored.deleted_at is not None


def test_soft_delete_keeps_order_history(session):
    customer = create_customer(session)
    volume = create_volume(session)
    order = order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 1}])
    order_service.change_order_status(session, order.id, "cancelled")

    customer_service.deactivate_customer(session, customer.id)

    session.expire_all()
    assert session.get(Order, order.id) is not None


def test_cannot_deactivate_customer_with_open_orders(session):
    customer = create_customer(session)
    volume = create_volume(session)
    order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 1}])

    with pytest.raises(ConflictError):
        customer_service.deactivate_customer(session, customer.id)

    session.expire_all()
    assert session.get(Customer, customer.id).deleted_at is None


def test_cannot_deactivate_twice(session):
    customer = create_customer(session)
    customer_service.deactivate_customer(session, customer.id)
    with pytest.raises(ConflictError):
        customer_service.deactivate_customer(session, customer.id)


def test_deactivate_unknown_customer(session):
    with pytest.raises(NotFoundError):
        customer_service.deactivate_customer(session, 9999)


def test_hard_delete_cancelled_order_removes_items_too(session):
    customer = create_customer(session)
    volume = create_volume(session)
    order = order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 2}])
    order_service.change_order_status(session, order.id, "cancelled")

    order_service.delete_cancelled_order(session, order.id)

    session.expire_all()
    assert session.get(Order, order.id) is None
    assert session.scalar(select(func.count()).select_from(OrderItem)) == 0


def test_cannot_delete_order_that_is_not_cancelled(session):
    customer = create_customer(session)
    volume = create_volume(session)
    order = order_service.place_order(session, customer.id, [{"volume_id": volume.id, "quantity": 1}])

    with pytest.raises(ConflictError):
        order_service.delete_cancelled_order(session, order.id)

    session.expire_all()
    assert session.get(Order, order.id) is not None


def test_delete_unknown_order(session):
    with pytest.raises(NotFoundError):
        order_service.delete_cancelled_order(session, 9999)
