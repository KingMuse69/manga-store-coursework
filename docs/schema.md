# Схема бази даних

## ER-діаграма

```mermaid
erDiagram
    AUTHORS ||--o{ MANGA_SERIES : "пише"
    PUBLISHERS ||--o{ MANGA_SERIES : "видає"
    MANGA_SERIES ||--o{ SERIES_GENRES : "має"
    GENRES ||--o{ SERIES_GENRES : "належить"
    MANGA_SERIES ||--o{ VOLUMES : "складається з"
    CUSTOMERS ||--o{ ORDERS : "оформлює"
    ORDERS ||--|{ ORDER_ITEMS : "містить"
    VOLUMES ||--o{ ORDER_ITEMS : "замовляється"

    CUSTOMERS {
        bigint id PK
        varchar email UK
        varchar full_name
        timestamptz created_at
        timestamptz updated_at
        timestamptz deleted_at
    }
    AUTHORS {
        bigint id PK
        varchar name UK
    }
    PUBLISHERS {
        bigint id PK
        varchar name UK
    }
    GENRES {
        bigint id PK
        varchar name UK
    }
    MANGA_SERIES {
        bigint id PK
        varchar title
        bigint author_id FK
        bigint publisher_id FK
        varchar status
        text description
        timestamptz created_at
    }
    SERIES_GENRES {
        bigint series_id PK
        bigint genre_id PK
    }
    VOLUMES {
        bigint id PK
        bigint series_id FK
        int volume_number
        varchar isbn UK
        numeric price
        int stock
        date release_date
        int version
        timestamptz created_at
    }
    ORDERS {
        bigint id PK
        bigint customer_id FK
        varchar status
        numeric total_amount
        int version
        timestamptz created_at
        timestamptz updated_at
    }
    ORDER_ITEMS {
        bigint id PK
        bigint order_id FK
        bigint volume_id FK
        int quantity
        numeric unit_price
    }
```

## Зв'язки

| Зв'язок | Тип | Поведінка при видаленні |
|---|---|---|
| authors → manga_series | один до багатьох | `RESTRICT`: не можна видалити автора, у якого є серії |
| publishers → manga_series | один до багатьох | `RESTRICT` |
| manga_series ↔ genres | багато до багатьох (через `series_genres`) | `CASCADE` для рядків зв'язку |
| manga_series → volumes | один до багатьох | `RESTRICT` |
| customers → orders | один до багатьох | `RESTRICT`: історія замовлень зберігається |
| orders → order_items | один до багатьох | `CASCADE`: позиції видаляються разом із замовленням |
| volumes → order_items | один до багатьох | `RESTRICT`: проданий том не можна видалити |

## Опис таблиць

### Таблиця: `customers`

Призначення: покупці магазину.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор покупця |
| email | VARCHAR(255) | UNIQUE, NOT NULL, CHECK (містить `@`) | Email, унікальний для кожного покупця |
| full_name | VARCHAR(150) | NOT NULL | Ім'я та прізвище |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час реєстрації |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час останньої зміни |
| deleted_at | TIMESTAMPTZ | NULL | Мітка м'якого видалення (NULL означає активний покупець) |

Зв'язки: один до багатьох з `orders`.

### Таблиця: `authors`

Призначення: автори манґи (мангаки).

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор автора |
| name | VARCHAR(150) | UNIQUE, NOT NULL | Ім'я автора |

### Таблиця: `publishers`

Призначення: видавництва.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор видавництва |
| name | VARCHAR(150) | UNIQUE, NOT NULL | Назва видавництва |

### Таблиця: `genres`

Призначення: довідник жанрів.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор жанру |
| name | VARCHAR(80) | UNIQUE, NOT NULL | Назва жанру |

### Таблиця: `manga_series`

Призначення: серії манґи (наприклад, «Berserk»).

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор серії |
| title | VARCHAR(200) | NOT NULL | Назва серії |
| author_id | BIGINT | NOT NULL, FK → authors(id) | Автор |
| publisher_id | BIGINT | NOT NULL, FK → publishers(id) | Видавництво |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'ongoing', CHECK IN (ongoing, completed, hiatus) | Стан виходу серії |
| description | TEXT | NULL | Опис |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час додавання |

Додатково: `UNIQUE (title, author_id)`: у одного автора не може бути двох серій з однаковою назвою.

Індекси: `idx_manga_series_author_id`, `idx_manga_series_publisher_id`, `idx_manga_series_title`.

### Таблиця: `series_genres`

Призначення: зв'язок «серія ↔ жанр» (багато до багатьох).

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| series_id | BIGINT | PK (складений), FK → manga_series(id) ON DELETE CASCADE | Серія |
| genre_id | BIGINT | PK (складений), FK → genres(id) ON DELETE CASCADE | Жанр |

Індекс: `idx_series_genres_genre_id` (пошук серій за жанром).

### Таблиця: `volumes`

Призначення: томи манґи. Це товар, який продається.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор тому |
| series_id | BIGINT | NOT NULL, FK → manga_series(id) | Серія |
| volume_number | INTEGER | NOT NULL, CHECK (> 0) | Номер тому в серії |
| isbn | VARCHAR(17) | UNIQUE, NOT NULL | ISBN тому |
| price | NUMERIC(10,2) | NOT NULL, CHECK (>= 0) | Поточна ціна |
| stock | INTEGER | NOT NULL, DEFAULT 0, CHECK (>= 0) | Кількість на складі |
| release_date | DATE | NULL | Дата виходу |
| version | INTEGER | NOT NULL, DEFAULT 1 | Версія рядка для оптимістичного блокування |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час додавання |

Додатково: `UNIQUE (series_id, volume_number)`: номер тому в серії не повторюється.

Індекси: `idx_volumes_series_id`.

### Таблиця: `orders`

Призначення: замовлення покупців.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор замовлення |
| customer_id | BIGINT | NOT NULL, FK → customers(id) | Покупець |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'pending', CHECK IN (pending, paid, shipped, cancelled) | Статус |
| total_amount | NUMERIC(12,2) | NOT NULL, DEFAULT 0, CHECK (>= 0) | Загальна сума |
| version | INTEGER | NOT NULL, DEFAULT 1 | Версія для оптимістичного блокування |
| created_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час створення |
| updated_at | TIMESTAMPTZ | NOT NULL, DEFAULT NOW() | Час останньої зміни |

Індекси: `idx_orders_customer_status (customer_id, status)`, `idx_orders_created_at`.

### Таблиця: `order_items`

Призначення: позиції замовлення.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| id | BIGSERIAL | PRIMARY KEY | Ідентифікатор позиції |
| order_id | BIGINT | NOT NULL, FK → orders(id) ON DELETE CASCADE | Замовлення |
| volume_id | BIGINT | NOT NULL, FK → volumes(id) | Том |
| quantity | INTEGER | NOT NULL, CHECK (> 0) | Кількість |
| unit_price | NUMERIC(10,2) | NOT NULL, CHECK (>= 0) | Ціна одного примірника на момент покупки |

Додатково: `UNIQUE (order_id, volume_id)`: один том входить у замовлення однією позицією.

Індекси: `idx_order_items_volume_id`.

## Індекси

| Індекс | Навіщо |
|---|---|
| `idx_volumes_series_id` | швидкий JOIN і вибірка томів серії |
| `idx_manga_series_title` | пошук і сортування серій за назвою |
| `idx_manga_series_author_id`, `idx_manga_series_publisher_id` | JOIN серій з авторами і видавництвами |
| `idx_series_genres_genre_id` | пошук серій за жанром (зворотний напрямок до первинного ключа) |
| `idx_orders_customer_status` | замовлення покупця за статусом; перевірка незавершених замовлень перед деактивацією |
| `idx_orders_created_at` | звіти за періодами |
| `idx_order_items_volume_id` | аналітика продажів за томами |

Унікальні обмеження (`email`, `isbn`, імена авторів, видавництв і жанрів) PostgreSQL також обслуговує автоматичними індексами.

## Рішення щодо дизайну

**Нормалізація (3НФ).** Кожен факт зберігається в одному місці: ім'я автора лише в `authors`, назва видавництва лише в `publishers`. Зв'язок «серія ↔ жанр» винесено в окрему таблицю `series_genres`, бо серія може мати кілька жанрів, а жанр належить багатьом серіям. Нетривіальних залежностей між неключовими полями немає.

**Том як товар.** Ціна й склад належать конкретному тому, а не серії, тому вони лежать у `volumes`.

**Свідомі компроміси.**

- `orders.total_amount` є похідним значенням (сума `quantity * unit_price` по позиціях). Воно збережене, щоб звіти не перераховували суму щоразу. Значення розраховує сервіс при створенні замовлення в тій самій транзакції, тому розбіжностей немає.
- `order_items.unit_price` дублює ціну тому, але це не помилка нормалізації: це історичний знімок. Якщо ціна тому зміниться, старі замовлення збережуть ціну, за якою їх купили. Це покрито тестом.

**Типи даних.** Гроші зберігаються в `NUMERIC`, а не у `FLOAT`, щоб не було похибок округлення. Час зберігається в `TIMESTAMPTZ` разом із часовим поясом. Ключі `BIGSERIAL` не вичерпаються з ростом даних.

**Цілісність даних.** Правильність даних гарантує сама база: `CHECK`-обмеження (ціна, склад, кількість, статуси), `UNIQUE` і зовнішні ключі працюють навіть при прямих запитах поза додатком. Це перевіряють тести в `test_db_constraints.py`.

**Політика видалення.** Довідкові й історичні дані захищені від випадкового видалення (`RESTRICT`). Каскадно видаляються лише залежні рядки, які не мають сенсу без «батька»: позиції замовлення та рядки `series_genres`. Покупці видаляються м'яко (`deleted_at`), щоб зберегти історію замовлень для аналітики.

**Блокування.** Створення замовлення використовує песимістичне блокування томів (`SELECT ... FOR UPDATE`), щоб двоє покупців не купили останній примірник. Зміна статусу замовлення використовує оптимістичне блокування: поле `version` збільшується при кожній зміні, і конфлікт виявляється через `WHERE version = ?`.
