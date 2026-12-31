-- Share of each first-seen cohort that shops again in later months, and value to date.
with cohort as (
    select cohort_month, months_since_first, count(*) as households,
           count(*) filter (where is_active) as active_households, sum(net_sales) as net_sales
    from mart_household_month group by all
)
select cohort_month, months_since_first, households, active_households,
       round(active_households / households, 4) as retention,
       round(sum(net_sales) over w / households, 2) as cumulative_sales_per_household
from cohort
window w as (partition by cohort_month order by months_since_first)
order by cohort_month, months_since_first;
