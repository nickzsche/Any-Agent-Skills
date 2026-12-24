set max_parallel_workers_per_gather=0; set random_page_cost=1.1; set jit=off;
explain (analyze, buffers, format json)
select i.sku, sum(i.qty * i.price) as revenue
from orders o join order_items i on i.order_id = o.id
where o.city = 'Ankara' and o.country = 'TR' and o.status = 'refunded'
group by i.sku order by revenue desc limit 20;
