create or replace table mart_weekly_performance as
select
    f.week_no,
    any_value(d.week_start)                                  as week_start,
    any_value(d.is_full_week)                                as is_full_week,
    max(d.holiday_name)                                      as holiday_name,
    sum(f.net_sales)                                         as net_sales,
    sum(f.shelf_value)                                       as shelf_value,
    sum(f.loyalty_discount)                                  as loyalty_discount,
    sum(f.coupon_match)                                      as coupon_match,
    sum(f.manufacturer_coupon)                               as manufacturer_coupon,
    count(distinct f.basket_id)                              as trips,
    count(distinct f.household_id)                           as active_households,
    avg(sum(f.net_sales)) over (order by f.week_no rows between 3 preceding and current row) as net_sales_4wk_avg
from fact_sales f
join dim_date d using (date_day)
group by f.week_no;
