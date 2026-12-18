"""Заповнення бази демо-даними: python -m src.seed

Дані створюються через ті самі сервіси, що й у додатку (place_order тощо),
тому всі правила (склад, ціни, статуси) дотримуються автоматично.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import func, select, update

from src.database import create_db_engine, create_session_factory
from src.models import Author, Customer, Genre, MangaSeries, Order, Publisher, Volume
from src.services import customer_service, order_service

# (назва, автор, видавництво, статус, жанри, ціна тому)
SERIES = [
    ("Berserk", "Kentaro Miura", "Dark Horse", "hiatus", ["Seinen", "Dark Fantasy"], "19.99"),
    ("One Piece", "Eiichiro Oda", "Viz Media", "ongoing", ["Shonen", "Adventure"], "9.99"),
    ("Death Note", "Tsugumi Ohba", "Viz Media", "completed", ["Thriller", "Mystery"], "9.99"),
    ("Fullmetal Alchemist", "Hiromu Arakawa", "Square Enix", "completed", ["Shonen", "Adventure", "Fantasy"], "11.99"),
    ("Vagabond", "Takehiko Inoue", "Kodansha", "hiatus", ["Seinen", "Action"], "17.99"),
    ("Monster", "Naoki Urasawa", "Shogakukan", "completed", ["Seinen", "Thriller"], "14.99"),
    ("Chainsaw Man", "Tatsuki Fujimoto", "Shueisha", "ongoing", ["Shonen", "Action", "Dark Fantasy"], "9.99"),
]
VOLUMES_PER_SERIES = 4
CUSTOMERS = [
    ("anna@example.com", "Анна Коваль"),
    ("bohdan@example.com", "Богдан Мельник"),
    ("kateryna@example.com", "Катерина Шевченко"),
    ("dmytro@example.com", "Дмитро Бондар"),
    ("olena@example.com", "Олена Ткаченко"),
]


def seed_catalog(session) -> None:
    genres: dict[str, Genre] = {}
    isbn_counter = 1
    for title, author, publisher, status, genre_names, price in SERIES:
        for name in genre_names:
            if name not in genres:
                genres[name] = Genre(name=name)
        series = MangaSeries(
            title=title,
            author=Author(name=author),
            publisher=session.scalar(select(Publisher).where(Publisher.name == publisher))
            or Publisher(name=publisher),
            status=status,
            genres=[genres[name] for name in genre_names],
        )
        session.add(series)
        session.flush()
        for number in range(1, VOLUMES_PER_SERIES + 1):
            # ISBN навчальні (вигадані)
            session.add(
                Volume(
                    series_id=series.id,
                    volume_number=number,
                    isbn=f"978-1-00-{isbn_counter:06d}-0",
                    price=Decimal(price),
                    stock=50,
                )
            )
            isbn_counter += 1
    session.commit()


def seed_orders(session) -> None:
    customers = [customer_service.register_customer(session, e, n) for e, n in CUSTOMERS]
    volume_ids = list(session.scalars(select(Volume.id).order_by(Volume.id)))

    # (покупець, [(індекс тому, кількість)], кінцевий статус, днів тому)
    plan = [
        (0, [(0, 2), (5, 1)], "shipped", 95),
        (0, [(8, 1)], "shipped", 70),
        (0, [(12, 3)], "paid", 40),
        (0, [(1, 1), (9, 1)], "shipped", 20),
        (0, [(16, 2)], "shipped", 5),
        (1, [(4, 1), (20, 2)], "shipped", 80),
        (1, [(5, 2)], "paid", 35),
        (1, [(24, 1)], "shipped", 10),
        (2, [(8, 2), (9, 1)], "shipped", 60),
        (2, [(13, 1)], "cancelled", 30),
        (3, [(2, 1)], "paid", 25),
        (3, [(17, 1), (21, 1)], "pending", 2),
        (4, [(0, 1)], "shipped", 15),
    ]
    now = datetime.now(timezone.utc)
    for customer_index, lines, final_status, days_ago in plan:
        order = order_service.place_order(
            session,
            customers[customer_index].id,
            [{"volume_id": volume_ids[i], "quantity": q} for i, q in lines],
        )
        steps = {
            "pending": [],
            "paid": ["paid"],
            "shipped": ["paid", "shipped"],
            "cancelled": ["cancelled"],
        }[final_status]
        for status in steps:
            order_service.change_order_status(session, order.id, status)
        # розкидаємо дати у минуле, щоб звіти по місяцях були цікавими
        session.execute(
            update(Order)
            .where(Order.id == order.id)
            .values(created_at=now - timedelta(days=days_ago))
        )
        session.commit()


def main() -> None:
    engine = create_db_engine()
    with create_session_factory(engine)() as session:
        if session.scalar(select(func.count(Customer.id))) or session.scalar(
            select(func.count(MangaSeries.id))
        ):
            print("База вже містить дані: пропускаю. (Щоб почати з нуля: docker compose down -v)")
            return
        seed_catalog(session)
        seed_orders(session)
        print(
            "Готово: "
            f"{session.scalar(select(func.count(MangaSeries.id)))} серій, "
            f"{session.scalar(select(func.count(Volume.id)))} томів, "
            f"{session.scalar(select(func.count(Customer.id)))} покупців, "
            f"{session.scalar(select(func.count(Order.id)))} замовлень."
        )


if __name__ == "__main__":
    main()
