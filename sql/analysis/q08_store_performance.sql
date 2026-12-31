-- Which larger stores lost sales, and was it fewer trips or smaller baskets?
with halves as (
    select store_id, case when week_no <= 26 then 1 else 2 end as half,
           sum(net_sales) as net_sales, count(distinct basket_id) as trips
    from fact_sales where week_no between 2 and 51 group by all
),
wide as (
    select store_id,
        sum(net_sales) filter (where half = 1) as s1, sum(net_sales) filter (where half = 2) as s2,
        sum(trips) filter (where half = 1) as t1, sum(trips) filter (where half = 2) as t2
    from halves group by store_id
)
select store_id, round(s1, 0) as sales_first_25wk, round(s2, 0) as sales_second_25wk,
       round(s2 / s1 - 1, 4) as sales_change, round(t2 / t1 - 1, 4) as trips_change,
       round((s2 / t2) / (s1 / t1) - 1, 4) as basket_change,
       round((s1 + s2) / sum(s1 + s2) over (), 4) as sales_share,
       rank() over (order by s2 - s1) as decline_rank
from wide where s1 >= 20000 and s2 is not null
order by s2 - s1;
