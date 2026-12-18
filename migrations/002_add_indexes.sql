-- Індекси для швидких JOIN, фільтрів і звітів

CREATE INDEX idx_manga_series_author_id ON manga_series(author_id);
CREATE INDEX idx_manga_series_publisher_id ON manga_series(publisher_id);
CREATE INDEX idx_manga_series_title ON manga_series(title);

CREATE INDEX idx_series_genres_genre_id ON series_genres(genre_id);

CREATE INDEX idx_volumes_series_id ON volumes(series_id);

CREATE INDEX idx_orders_customer_status ON orders(customer_id, status);
CREATE INDEX idx_orders_created_at ON orders(created_at);

CREATE INDEX idx_order_items_volume_id ON order_items(volume_id);