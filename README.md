# Manga Store: курсова робота з баз даних

Backend-додаток інтернет-магазину манґи. Показує роботу з реляційною базою даних PostgreSQL: нормалізована схема, транзакційні сценарії, блокування, прості та аналітичні SQL-запити, тести та контейнеризація.

**Предметна область.** Магазин продає томи манґи. Томи належать серіям, серії мають автора, видавництво та жанри. Покупці оформлюють замовлення з кількох томів, замовлення проходять статуси `pending → paid → shipped` або `cancelled`.

**Виконав:** Bilash Oleksii | IM-52 (індивідуальна робота).

## Технологічний стек

| Компонент | Технологія |
|---|---|
| Мова | Python 3.13 |
| База даних | PostgreSQL 16 |
| ORM / SQL builder | SQLAlchemy 2.0 (ORM для сценаріїв, Core для аналітичних запитів) |
| Драйвер | psycopg 3 |
| Тестування | pytest, pytest-cov |
| Контейнеризація | Docker Compose |

## Вимоги

- Docker Desktop (разом із Docker Compose)
- Git

Python і PostgreSQL окремо встановлювати не потрібно: усе працює в контейнерах.

## Налаштування

```bash
git clone https://github.com/KingMuse69/manga-store-coursework.git
cd manga-store-coursework
```

Створіть файл `.env` зі змінними середовища:

```bash
# Windows (PowerShell)
copy .env.example .env
# Linux / macOS
cp .env.example .env
```

Запустіть сервіси:

```bash
docker compose up -d --build
```

Під час першого запуску PostgreSQL автоматично виконує SQL-файли з папки `migrations/` (схема і індекси). Дані зберігаються у Docker volume `pgdata`. Щоб почати з порожньої бази, виконайте `docker compose down -v` і запустіть сервіси знову.

## Запуск додатку

Заповнити базу демо-даними (7 серій, 28 томів, 5 покупців, 13 замовлень):

```bash
docker compose exec app python -m src.seed
```

Показати роботу всіх сценаріїв (пошук, каталог, аналітика, створення та скасування замовлення, обробка помилок):

```bash
docker compose exec app python -m src.demo
```

Підключитися до бази напряму (наприклад, з pgAdmin або DBeaver): host `localhost`, port `5433`, база `manga`, користувач і пароль із файлу `.env`.

## Запуск тестів

Усі тести разом із покриттям:

```bash
docker compose exec app pytest --cov=src --cov-report=term-missing
```

Тільки модульні тести (без бази):

```bash
docker compose exec app pytest test/unit
```

Конкретний файл:

```bash
docker compose exec app pytest test/integration/test_order_creation.py
```

Інтеграційні тести самі створюють окрему базу `manga_test` і очищають її перед кожним тестом, тому основна база не змінюється.

## Структура проєкту

```
├── docker-compose.yml        # сервіси db (PostgreSQL) і app (Python)
├── Dockerfile                # образ додатку
├── .env.example              # приклад змінних середовища
├── requirements.txt          # залежності Python
├── pytest.ini, .coveragerc   # налаштування тестів і покриття
├── migrations/               # SQL-міграції (схема, індекси)
├── docs/
│   ├── schema.md             # схема БД, ER-діаграма, рішення щодо дизайну
│   └── queries.md            # складні запити з поясненнями
├── src/
│   ├── models/               # ORM-моделі (таблиці як Python-класи)
│   ├── repositories/         # доступ до даних: SELECT-запити та аналітика
│   ├── services/             # бізнес-логіка: транзакції, валідація, блокування
│   ├── config.py, database.py, exceptions.py
│   ├── seed.py               # демо-дані
│   └── demo.py               # демонстрація сценаріїв
└── test/
    ├── integration/          # тести з реальною базою
    └── unit/                 # тести логіки без бази
```

Код розділений на шари: **моделі** описують таблиці, **репозиторії** містять запити, **сервіси** містять бізнес-правила і керують транзакціями.

## Реалізовані сценарії

| Вимога | Реалізація |
|---|---|
| Створення | `order_service.place_order`: замовлення, позиції та зменшення складу в одній транзакції, відкат при будь-якій помилці, песимістичне блокування томів (`SELECT ... FOR UPDATE`) |
| Створення | `customer_service.register_customer`: валідація даних, обробка унікального email |
| Оновлення | `order_service.change_order_status`: правила переходів статусів, повернення товару на склад при скасуванні, оптимістичне блокування через `version` |
| Видалення | `customer_service.deactivate_customer`: soft delete (`deleted_at`) |
| Видалення | `order_service.delete_cancelled_order`: hard delete із каскадним видаленням позицій |
| Прості SELECT | `catalog_repository.list_volumes_by_series`, `catalog_repository.search_series`, `order_repository.list_by_status` |
| Аналітика | `analytics_repository`: топ томів за жанрами, виручка за місяцями, цінність покупців (див. `docs/queries.md`) |

## Приклади використання

```python
from src.database import create_db_engine, create_session_factory
from src.services import order_service
from src.repositories import analytics_repository, catalog_repository

session = create_session_factory(create_db_engine())()

# Пошук серій за частиною назви або автора
catalog_repository.search_series(session, "berserk")

# Створення замовлення з двома позиціями
order = order_service.place_order(
    session,
    customer_id=1,
    items=[{"volume_id": 1, "quantity": 2}, {"volume_id": 5, "quantity": 1}],
)
print(order.id, order.total_amount, len(order.items))

# Оплата замовлення; expected_version захищає від одночасних змін
order_service.change_order_status(session, order.id, "paid", expected_version=order.version)

# Скасування повертає товар на склад
order_service.change_order_status(session, order.id, "cancelled")

# Аналітика
analytics_repository.top_volumes_per_genre(session, top_n=3)
```

Помилки бізнес-логіки описані в `src/exceptions.py` (наприклад, `InsufficientStockError`, `InvalidStatusTransitionError`, `ConcurrentUpdateError`).

## Документація

- [docs/schema.md](docs/schema.md): схема бази даних, ER-діаграма, рішення щодо дизайну
- [docs/queries.md](docs/queries.md): складні аналітичні запити з поясненнями

ISBN у демо-даних вигадані й використовуються лише для навчання.

## Наукове обґрунтування вибору теми

Чому саме магазин манґи? Тому що манґа це література, і ось строге доведення:

<p align="center">
  <img src="docs/assets/manga-is-literature.jpg" alt="Дошка з доведенням, що manga = literature" width="640">
</p>

Отже, **manga = literature**, а база даних літератури, як відомо, мусить бути в третій нормальній формі. Що й було зроблено (див. [docs/schema.md](docs/schema.md)). Q.E.D.

---

<p align="center">
  Зроблено з любов'ю до манґи, PostgreSQL і безсонних ночей.<br>
  <b>Bilash Oleksii | IM-52</b>
</p>
