-- Spend by household in weeks counted from each campaign's start (week 0 = first 7 days).
-- Sparse: a missing row means no purchase. Includes everyone, contacted or not.
create or replace table mart_campaign_panel as
select
    c.campaign_id, f.household_id,
    cast(floor(date_diff('day', c.start_date, f.date_day) / 7.0) as integer) as relative_week,
    cast(sum(f.net_sales) as double)                          as net_sales,
    count(distinct f.basket_id)                               as trips,
    cast(sum(f.net_sales) filter (where b.product_id is not null) as double) as promoted_sales,
    cast(sum(f.loyalty_discount) as double)                   as loyalty_discount,
    cast(sum(f.manufacturer_coupon) as double)                as manufacturer_coupon,
    cast(sum(f.coupon_match) as double)                       as coupon_match
from dim_campaign c
join fact_sales f
  on f.date_day >= c.start_date - interval 126 day and f.date_day < c.start_date + interval 42 day
left join bridge_campaign_product b on b.campaign_id = c.campaign_id and b.product_id = f.product_id
group by all;
