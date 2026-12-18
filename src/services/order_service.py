"""Бізнес-логіка замовлень: створення, зміна статусу, видалення."""
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from src.database import transaction
from src.exceptions import (
    ConcurrentUpdateError, ConflictError, InsufficientStockError, NotFoundError,
)
from src.models import Order, OrderItem
from src.repositories import catalog_repository, customer_repository, order_repository
from src.services.validators import (
    calculate_total, normalize_order_items, validate_status_transition,
)


def place_order(session: Session, customer_id: int, items: list[dict]) -> Order:
    """Створює замовлення з кількома позиціями та зменшує склад.

    items: [{"volume_id": 1, "quantity": 2}, ...]

    Усе відбувається в одній транзакції: якщо хоч одна перевірка не пройшла,
    не збережеться нічого (ні замовлення, ні зміни складу).
    Томи блокуються (SELECT ... FOR UPDATE), тому два покупці не зможуть
    одночасно купити останній примірник (песимістичне блокування).
    """
    normalized = normalize_order_items(items)  # перевірка до звернення до бази

    try:
        with transaction(session):
            customer = customer_repository.get_by_id(session, customer_id)
            if customer is None or customer.deleted_at is not None:
                raise NotFoundError(f"Активного покупця {customer_id} не знайдено")

            volume_ids = sorted(volume_id for volume_id, _ in normalized)
            volumes = catalog_repository.get_volumes_for_update(session, volume_ids)
            volumes_by_id = {volume.id: volume for volume in volumes}

            missing = set(volume_ids) - set(volumes_by_id)
            if missing:
                raise NotFoundError(f"Томи не знайдено: {sorted(missing)}")

            order = Order(customer=customer, status="pending")
            session.add(order)

            priced_lines = []
            for volume_id, quantity in normalized:
                volume = volumes_by_id[volume_id]
                if volume.stock < quantity:
                    raise InsufficientStockError(
                        f"Тому {volume_id}: на складі {volume.stock}, потрібно {quantity}"
                    )
                volume.stock -= quantity
                order.items.append(
                    OrderItem(volume=volume, quantity=quantity, unit_price=volume.price)
                )
                priced_lines.append({"price": volume.price, "quantity": quantity})

            order.total_amount = calculate_total(priced_lines)
            session.flush()  # отримуємо id замовлення
    except IntegrityError as exc:
        raise ConflictError("Не вдалося створити замовлення: порушено обмеження бази") from exc
    except StaleDataError as exc:
        raise ConcurrentUpdateError("Дані змінили паралельно, спробуйте ще раз") from exc
    return order


def change_order_status(
    session: Session,
    order_id: int,
    new_status: str,
    expected_version: int | None = None,
) -> Order:
    """Змінює статус замовлення за правилами переходів.

    Скасування повертає товар на склад.
    expected_version: версія замовлення, яку бачив користувач. Якщо в базі вже
    інша версія, значить хтось змінив замовлення раніше (оптимістичне блокування).
    """
    try:
        with transaction(session):
            order = order_repository.get_by_id(session, order_id)
            if order is None:
                raise NotFoundError(f"Замовлення {order_id} не знайдено")
            if expected_version is not None and order.version != expected_version:
                raise ConcurrentUpdateError(
                    f"Замовлення {order_id} змінено іншим користувачем "
                    f"(очікувалась версія {expected_version}, зараз {order.version})"
                )

            validate_status_transition(order.status, new_status)

            if new_status == "cancelled":
                volume_ids = sorted(item.volume_id for item in order.items)
                volumes = catalog_repository.get_volumes_for_update(session, volume_ids)
                volumes_by_id = {volume.id: volume for volume in volumes}
                for item in order.items:
                    volumes_by_id[item.volume_id].stock += item.quantity

            order.status = new_status
            session.flush()  # UPDATE ... WHERE id=? AND version=? (перевірка версії)
    except StaleDataError as exc:
        raise ConcurrentUpdateError(
            f"Замовлення {order_id} змінено паралельно, спробуйте ще раз"
        ) from exc
    return order


def delete_cancelled_order(session: Session, order_id: int) -> None:
    """Жорстке видалення (hard delete): можна видалити лише скасоване замовлення.

    Позиції замовлення видаляються каскадом.
    """
    with transaction(session):
        order = order_repository.get_by_id(session, order_id)
        if order is None:
            raise NotFoundError(f"Замовлення {order_id} не знайдено")
        if order.status != "cancelled":
            raise ConflictError(
                f"Видалити можна лише скасоване замовлення, а статус: '{order.status}'"
            )
        session.delete(order)
