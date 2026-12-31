-- Complete household-by-month grid, so months with no purchase are visible as zeros.
create or replace table mart_household_month as
with months as (select distinct month_start, month_no from dim_date where year(date_day) = 2017),
activity as (
    select household_id, d.month_start,
           sum(net_sales) as net_sales, count(distinct basket_id) as trips,
           sum(loyalty_discount) as loyalty_discount, sum(shelf_value) as shelf_value
    from fact_sales f join dim_date d using (date_day)
    group by all
),
first_seen as (
    select household_id, cast(date_trunc('month', min(date_day)) as date) as cohort_month
    from fact_sales group by household_id
)
select
    s.household_id, s.cohort_month, m.month_start,
    cast(date_diff('month', s.cohort_month, m.month_start) as integer) as months_since_first,
    coalesce(a.net_sales, 0) as net_sales, coalesce(a.trips, 0) as trips,
    coalesce(a.loyalty_discount, 0) as loyalty_discount, coalesce(a.shelf_value, 0) as shelf_value,
    a.household_id is not null as is_active
from first_seen s
join months m on m.month_start >= s.cohort_month
left join activity a on a.household_id = s.household_id and a.month_start = m.month_start;
