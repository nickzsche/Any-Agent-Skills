create statistics orders_corr (dependencies, mcv) on city, country, status from orders;
create index orders_city_status on orders (city, status, country);
create index order_items_cover on order_items (order_id) include (sku, qty, price);
vacuum analyze;
