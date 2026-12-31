-- Input to the price and promotion model. Only stores covered by the promotion feed.
create or replace table mart_product_week as
with sales as (
    select product_id, week_no, sum(quantity) as units, sum(net_sales) as net_sales,
           sum(shelf_value) as shelf_value
    from fact_sales
    join dim_store using (store_id)
    join dim_product using (product_id)
    where has_promotion_feed and has_unit_quantity and quantity > 0 and week_no between 2 and 52
    group by all
),
eligible as (
    select product_id from sales
    group by product_id having count(*) >= 40 and sum(units) >= 200
),
feed_stores as (select count(*) as n from dim_store where has_promotion_feed),
promo as (
    select product_id, week_no,
           count(*) filter (where on_display) / any_value(n) as display_share,
           count(*) filter (where in_mailer) / any_value(n)  as mailer_share
    from fact_promotion cross join feed_stores
    where product_id in (select product_id from eligible)
    group by all
)
select s.*, s.net_sales / s.units as net_price, s.shelf_value / s.units as shelf_price,
       coalesce(p.display_share, 0) as display_share, coalesce(p.mailer_share, 0) as mailer_share,
       d.department, d.product_category, d.brand
from sales s
join eligible using (product_id)
join dim_product d using (product_id)
left join promo p using (product_id, week_no);
