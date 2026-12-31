-- What changed sales between the first and last full quarter? (13 weeks each)
-- sales = active households x trips per household x sales per trip; log shares add up exactly.
with periods as (
    select case when week_no between 2 and 14 then 'first' else 'last' end as period,
           sum(net_sales) as net_sales, count(distinct household_id) as households,
           count(distinct basket_id) as trips
    from fact_sales where week_no between 2 and 14 or week_no between 40 and 52
    group by all
),
wide as (
    select
        max(net_sales) filter (where period = 'first') as s1, max(net_sales) filter (where period = 'last') as s2,
        max(households) filter (where period = 'first') as h1, max(households) filter (where period = 'last') as h2,
        max(trips) filter (where period = 'first') as t1, max(trips) filter (where period = 'last') as t2
    from periods
),
effects as (
    select 1 as sort_order, 'Active households' as driver, h1 as first_13wk, h2 as last_13wk, ln(h2 / h1) as log_change, * from wide
    union all select 2, 'Trips per household', t1 / h1, t2 / h2, ln((t2 / h2) / (t1 / h1)), * from wide
    union all select 3, 'Sales per trip', s1 / t1, s2 / t2, ln((s2 / t2) / (s1 / t1)), * from wide
)
select sort_order, driver, round(first_13wk, 2) as first_13wk, round(last_13wk, 2) as last_13wk,
       round(exp(log_change) - 1, 4) as pct_change,
       round((s2 - s1) * log_change / ln(s2 / s1), 0) as sales_effect,
       round(s1, 0) as sales_first, round(s2, 0) as sales_last
from effects order by sort_order;
