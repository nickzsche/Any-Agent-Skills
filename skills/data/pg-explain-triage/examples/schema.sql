create table orders (id int primary key, city text, country text, created date, status text);
create table order_items (order_id int, sku int, qty int, price numeric);
create index order_items_order_id on order_items(order_id);
select setseed(0.42);
insert into orders select g, case when g%20=0 then 'Ankara' else 'City'||(g%50) end, case when g%20=0 then 'TR' else 'C'||(g%30) end,
  date '2025-01-01' + g%365, case when g%4=0 then 'refunded' else 'paid' end from generate_series(1,200000) g;
insert into order_items select 1+(random()*199999)::int, (random()*5000)::int, 1+(random()*5)::int, (random()*100)::numeric(8,2) from generate_series(1,1200000);
vacuum analyze;
