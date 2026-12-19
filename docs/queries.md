# Складні запити

У виручку входять лише оплачені (`paid`) та відправлені (`shipped`) замовлення. Скасовані й ті, що чекають оплати, не враховуються. Запити написано засобами SQLAlchemy Core (`src/repositories/analytics_repository.py`), нижче наведено SQL, який вони генерують для PostgreSQL. Усі значення передаються як параметри, тому SQL-ін'єкції неможливі.

Приклади виводу отримано на демо-даних (`python -m src.seed`). Дати замовлень у демо-даних відраховуються від дня запуску seed, тому місяці у ваших результатах можуть відрізнятися.

## Запит 1: Топ-3 томи за виручкою в кожному жанрі

Функція: `top_volumes_per_genre(session, top_n=3)`

**Бізнес-питання.** Які томи найкраще продаються в кожному жанрі? Відповідь допомагає вирішувати, що закуповувати і виносити на головну сторінку.

**SQL-запит:**

```sql
WITH ranked AS (
    SELECT
        genres.name AS genre,
        volumes.id AS volume_id,
        manga_series.title AS series_title,
        volumes.volume_number AS volume_number,
        sum(order_items.quantity) AS units_sold,
        sum(order_items.quantity * order_items.unit_price) AS revenue,
        row_number() OVER (
            PARTITION BY genres.id
            ORDER BY sum(order_items.quantity * order_items.unit_price) DESC, volumes.id
        ) AS rank_in_genre
    FROM order_items
    JOIN orders        ON orders.id = order_items.order_id
    JOIN volumes       ON volumes.id = order_items.volume_id
    JOIN manga_series  ON manga_series.id = volumes.series_id
    JOIN series_genres ON series_genres.series_id = manga_series.id
    JOIN genres        ON genres.id = series_genres.genre_id
    WHERE orders.status IN ('paid', 'shipped')
    GROUP BY genres.id, genres.name, volumes.id, manga_series.title, volumes.volume_number
)
SELECT genre, volume_id, series_title, volume_number, units_sold, revenue, rank_in_genre
FROM ranked
WHERE rank_in_genre <= 3
ORDER BY genre, rank_in_genre;
```

**Пояснення:**

- `JOIN` шести таблиць: від позицій замовлення до жанру тому (через серію і таблицю зв'язку).
- `WHERE` залишає лише оплачені та відправлені замовлення.
- `GROUP BY` рахує кількість проданих примірників і виручку окремо для кожного тому в кожному жанрі.
- Віконна функція `ROW_NUMBER() OVER (PARTITION BY genre ...)` нумерує томи всередині кожного жанру за спаданням виручки. Додаткове сортування за `volumes.id` робить результат стабільним, коли виручка однакова.
- CTE `ranked` потрібен, бо в `WHERE` не можна використовувати віконну функцію напряму. Зовнішній запит відбирає перші три місця.
- Якщо серія має кілька жанрів, її том потрапляє в рейтинг кожного жанру.

**Приклад виводу (фрагмент):**

| genre | series_title | volume_number | units_sold | revenue | rank_in_genre |
|---|---|---|---|---|---|
| Dark Fantasy | Berserk | 1 | 3 | 59.97 | 1 |
| Dark Fantasy | Berserk | 2 | 1 | 19.99 | 2 |
| Dark Fantasy | Berserk | 3 | 1 | 19.99 | 3 |
| Seinen | Berserk | 1 | 3 | 59.97 | 1 |
| Seinen | Vagabond | 1 | 2 | 35.98 | 2 |
| Seinen | Monster | 1 | 2 | 29.98 | 3 |
| Shonen | Fullmetal Alchemist | 1 | 3 | 35.97 | 1 |
| Shonen | One Piece | 2 | 3 | 29.97 | 2 |
| Shonen | One Piece | 1 | 1 | 9.99 | 3 |

## Запит 2: Щомісячна виручка за жанрами

Функція: `monthly_revenue_by_genre(session, min_revenue=0)`

**Бізнес-питання.** Як змінюється виручка за місяцями і які жанри приносять найбільше? Параметр `min_revenue` відсікає жанри з малою виручкою.

**SQL-запит:**

```sql
SELECT
    genres.name AS genre,
    date_trunc('month', orders.created_at) AS month,
    count(DISTINCT orders.id) AS order_count,
    sum(order_items.quantity * order_items.unit_price) AS total_revenue
FROM orders
JOIN order_items   ON order_items.order_id = orders.id
JOIN volumes       ON volumes.id = order_items.volume_id
JOIN series_genres ON series_genres.series_id = volumes.series_id
JOIN genres        ON genres.id = series_genres.genre_id
WHERE orders.status IN ('paid', 'shipped')
GROUP BY genres.name, date_trunc('month', orders.created_at)
HAVING sum(order_items.quantity * order_items.unit_price) > 0   -- min_revenue
ORDER BY month DESC, total_revenue DESC, genre;
```

**Пояснення:**

- `JOIN` п'яти таблиць: замовлення, позиції, томи, зв'язок «серія ↔ жанр» і жанри.
- `DATE_TRUNC('month', ...)` зводить дату до першого числа місяця, щоб групувати за місяцями.
- `COUNT(DISTINCT orders.id)` рахує замовлення без дублів: одне замовлення має кілька позицій, і без `DISTINCT` воно було б пораховане кілька разів.
- `GROUP BY` групує за жанром і місяцем, `SUM` обчислює виручку групи.
- `HAVING` фільтрує вже згруповані результати за сумою виручки; у `WHERE` агрегат використовувати не можна.
- Сортування: найновіші місяці першими, всередині місяця за спаданням виручки.
- Якщо серія має кілька жанрів, її виручка рахується в кожному з них, тому сума по жанрах може перевищувати загальну виручку магазину.

**Приклад виводу (фрагмент):**

| genre | month | order_count | total_revenue |
|---|---|---|---|
| Seinen | 2026-12-01 | 2 | 55.97 |
| Action | 2026-12-01 | 2 | 45.97 |
| Dark Fantasy | 2026-12-01 | 2 | 29.98 |
| Adventure | 2026-11-01 | 2 | 55.95 |
| Shonen | 2026-11-01 | 2 | 55.95 |
| Mystery | 2026-10-01 | 2 | 39.96 |
| Seinen | 2026-09-01 | 2 | 69.96 |

## Запит 3: Цінність покупців і їхній рівень (LTV)

Функція: `customer_lifetime_value(session, min_spent=0)`

**Бізнес-питання.** Хто наші найцінніші покупці і як давно вони з нами? Рівень покупця допомагає планувати знижки та розсилки.

**SQL-запит:**

```sql
WITH customer_stats AS (
    SELECT
        customers.id AS customer_id,
        customers.full_name AS full_name,
        count(orders.id) AS order_count,
        sum(orders.total_amount) AS total_spent,
        avg(orders.total_amount) AS avg_order_value,
        min(orders.created_at) AS first_order,
        max(orders.created_at) AS last_order
    FROM customers
    JOIN orders ON orders.customer_id = customers.id
    WHERE orders.status IN ('paid', 'shipped')
    GROUP BY customers.id, customers.full_name
)
SELECT
    customer_id,
    full_name,
    order_count,
    total_spent,
    round(avg_order_value, 2) AS avg_order_value,
    EXTRACT(day FROM last_order - first_order) AS lifetime_days,
    CASE
        WHEN order_count >= 5 THEN 'VIP'
        WHEN order_count >= 3 THEN 'Regular'
        ELSE 'Occasional'
    END AS customer_tier
FROM customer_stats
WHERE total_spent > 0   -- min_spent
ORDER BY total_spent DESC, customer_id;
```

**Пояснення:**

- CTE `customer_stats` збирає статистику по кожному покупцю: кількість замовлень (`COUNT`), загальну суму (`SUM`), середній чек (`AVG`), дати першого й останнього замовлення (`MIN`, `MAX`).
- Зовнішній запит додає похідні поля: `EXTRACT(day FROM last_order - first_order)` показує, скільки днів покупець з нами, а `CASE` визначає рівень: VIP (5 і більше замовлень), Regular (3-4), Occasional (менше 3).
- Покупці без оплачених замовлень у результат не потрапляють (внутрішній `JOIN` і фільтр за статусом).
- Параметр `min_spent` відсікає покупців із малими витратами.

**Приклад виводу:**

| full_name | order_count | total_spent | avg_order_value | lifetime_days | customer_tier |
|---|---|---|---|---|---|
| Анна Коваль | 5 | 161.89 | 32.38 | 90 | VIP |
| Богдан Мельник | 3 | 69.94 | 23.31 | 70 | Regular |
| Катерина Шевченко | 1 | 29.97 | 29.97 | 0 | Occasional |
| Дмитро Бондар | 1 | 19.99 | 19.99 | 0 | Occasional |
| Олена Ткаченко | 1 | 19.99 | 19.99 | 0 | Occasional |

## Прості запити

Реалізовані в `catalog_repository.py` та `order_repository.py`.

| Функція | Що робить | Що демонструє |
|---|---|---|
| `list_volumes_by_series` | томи серії з фільтром за ціною та наявністю | `WHERE` з кількома умовами, `JOIN`, `ORDER BY`, `LIMIT/OFFSET` |
| `search_series` | пошук серій за частиною назви або автора | `ILIKE`, `JOIN`, екранування спецсимволів `%` і `_` |
| `list_by_status` | замовлення за статусом разом з іменем покупця | `JOIN` із фільтром, сортування, пагінація |
