-- Початкова схема бази даних для магазину манґи

CREATE TABLE customers (
    id          BIGSERIAL PRIMARY KEY,
    email       VARCHAR(255) NOT NULL UNIQUE,
    full_name   VARCHAR(150) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    deleted_at  TIMESTAMPTZ,
    CONSTRAINT chk_customers_email CHECK (POSITION('@' IN email) > 1)
);

CREATE TABLE authors (
    id    BIGSERIAL PRIMARY KEY,
    name  VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE publishers (
    id    BIGSERIAL PRIMARY KEY,
    name  VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE genres (
    id    BIGSERIAL PRIMARY KEY,
    name  VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE manga_series (
    id            BIGSERIAL PRIMARY KEY,
    title         VARCHAR(200) NOT NULL,
    author_id     BIGINT NOT NULL REFERENCES authors(id) ON DELETE RESTRICT,
    publisher_id  BIGINT NOT NULL REFERENCES publishers(id) ON DELETE RESTRICT,
    status        VARCHAR(20) NOT NULL DEFAULT 'ongoing',
    description   TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_series_status CHECK (status IN ('ongoing', 'completed', 'hiatus')),
    CONSTRAINT uq_series_title_author UNIQUE (title, author_id)
);

CREATE TABLE series_genres (
    series_id  BIGINT NOT NULL REFERENCES manga_series(id) ON DELETE CASCADE,
    genre_id   BIGINT NOT NULL REFERENCES genres(id) ON DELETE CASCADE,
    PRIMARY KEY (series_id, genre_id)
);

CREATE TABLE volumes (
    id             BIGSERIAL PRIMARY KEY,
    series_id      BIGINT NOT NULL REFERENCES manga_series(id) ON DELETE RESTRICT,
    volume_number  INTEGER NOT NULL,
    isbn           VARCHAR(17) NOT NULL UNIQUE,
    price          NUMERIC(10, 2) NOT NULL,
    stock          INTEGER NOT NULL DEFAULT 0,
    release_date   DATE,
    version        INTEGER NOT NULL DEFAULT 1,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_volumes_number CHECK (volume_number > 0),
    CONSTRAINT chk_volumes_price CHECK (price >= 0),
    CONSTRAINT chk_volumes_stock CHECK (stock >= 0),
    CONSTRAINT uq_volumes_series_number UNIQUE (series_id, volume_number)
);

CREATE TABLE orders (
    id            BIGSERIAL PRIMARY KEY,
    customer_id   BIGINT NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    status        VARCHAR(20) NOT NULL DEFAULT 'pending',
    total_amount  NUMERIC(12, 2) NOT NULL DEFAULT 0,
    version       INTEGER NOT NULL DEFAULT 1,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_orders_status CHECK (status IN ('pending', 'paid', 'shipped', 'cancelled')),
    CONSTRAINT chk_orders_total CHECK (total_amount >= 0)
);

CREATE TABLE order_items (
    id          BIGSERIAL PRIMARY KEY,
    order_id    BIGINT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    volume_id   BIGINT NOT NULL REFERENCES volumes(id) ON DELETE RESTRICT,
    quantity    INTEGER NOT NULL,
    unit_price  NUMERIC(10, 2) NOT NULL,
    CONSTRAINT chk_items_quantity CHECK (quantity > 0),
    CONSTRAINT chk_items_price CHECK (unit_price >= 0),
    CONSTRAINT uq_items_order_volume UNIQUE (order_id, volume_id)
);