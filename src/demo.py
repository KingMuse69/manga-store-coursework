"""Демонстрація роботи додатку: python -m src.demo (спершу python -m src.seed)."""
from sqlalchemy import select

from src.database import create_db_engine, create_session_factory
from src.exceptions import AppError
from src.models import Customer, Volume
from src.repositories import analytics_repository, catalog_repository, order_repository
from src.services import order_service


def show(title: str, rows: list[dict]) -> None:
    print(f"\n=== {title} ===")
    for row in rows:
        print({key: (str(value) if not isinstance(value, (int, str)) else value) for key, value in row.items()})
    if not rows:
        print("(порожньо)")


def main() -> None:
    engine = create_db_engine()
    with create_session_factory(engine)() as session:
        show("Пошук серій за словом 'on'", catalog_repository.search_series(session, "on"))
        berserk = catalog_repository.search_series(session, "Berserk")[0]
        show(
            "Томи Berserk у наявності, від найдорожчого",
            catalog_repository.list_volumes_by_series(
                session, berserk["id"], in_stock_only=True, sort="price_desc", limit=3
            ),
        )
        show("Замовлення в очікуванні оплати", order_repository.list_by_status(session, "pending"))

        show("Топ-3 томи в кожному жанрі", analytics_repository.top_volumes_per_genre(session))
        show("Виручка за місяцями і жанрами", analytics_repository.monthly_revenue_by_genre(session))
        show("Цінність покупців (LTV)", analytics_repository.customer_lifetime_value(session))

        print("\n=== Створення замовлення ===")
        customer = session.scalars(select(Customer).order_by(Customer.id)).first()
        volume = session.scalars(select(Volume).order_by(Volume.id)).first()
        order = order_service.place_order(
            session, customer.id, [{"volume_id": volume.id, "quantity": 1}]
        )
        print(f"Замовлення #{order.id}, сума {order.total_amount}, позицій: {len(order.items)}")

        print("\n=== Помилка: замовляємо більше, ніж є на складі ===")
        try:
            order_service.place_order(
                session, customer.id, [{"volume_id": volume.id, "quantity": 10_000}]
            )
        except AppError as error:
            print(f"{type(error).__name__}: {error}")

        print("\n=== Скасування замовлення повертає товар на склад ===")
        cancelled = order_service.change_order_status(session, order.id, "cancelled")
        print(f"Статус: {cancelled.status}, версія: {cancelled.version}")


if __name__ == "__main__":
    main()
