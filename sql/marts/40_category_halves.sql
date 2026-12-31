-- Two equal 25-week periods. The change in sales splits exactly into volume, price and range.
create or replace table mart_category_halves as
with product_half as (
    select product_id, case when week_no <= 26 then 1 else 2 end as half,
           sum(net_sales) as net_sales, sum(quantity) as units
    from fact_sales join dim_product using (product_id)
    where week_no between 2 and 51 and has_unit_quantity and quantity > 0
    group by all
),
paired as (
    select product_id,
        coalesce(sum(net_sales) filter (where half = 1), 0) as sales_1,
        coalesce(sum(net_sales) filter (where half = 2), 0) as sales_2,
        coalesce(sum(units) filter (where half = 1), 0)     as units_1,
        coalesce(sum(units) filter (where half = 2), 0)     as units_2
    from product_half group by product_id
)
select
    p.department, p.product_category,
    sum(sales_1) as sales_first_25wk,
    sum(sales_2) as sales_second_25wk,
    sum(sales_2 - sales_1) as sales_change,
    sum(case when units_1 > 0 and units_2 > 0
             then (units_2 - units_1) * (sales_1 / units_1 + sales_2 / units_2) / 2 else 0 end) as volume_effect,
    sum(case when units_1 > 0 and units_2 > 0
             then (sales_2 / units_2 - sales_1 / units_1) * (units_1 + units_2) / 2 else 0 end) as price_effect,
    sum(case when units_1 = 0 or units_2 = 0 then sales_2 - sales_1 else 0 end) as range_effect
from paired join dim_product p using (product_id)
group by all;
