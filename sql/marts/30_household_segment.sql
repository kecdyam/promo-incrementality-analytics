-- Recency, frequency and value scored in quintiles at the end of the observed year.
create or replace table mart_household_segment as
with base as (
    select
        household_id,
        date_diff('day', max(date_day), date '2017-12-31')              as recency_days,
        count(distinct basket_id)                                       as trips,
        sum(net_sales)                                                  as net_sales,
        sum(loyalty_discount + coupon_match) / nullif(sum(shelf_value), 0) as discount_rate,
        sum(net_sales) filter (where p.brand = 'Private') / nullif(sum(net_sales), 0) as private_label_share
    from fact_sales f join dim_product p using (product_id)
    group by household_id
),
scored as (
    select *,
        ntile(5) over (order by recency_days desc, household_id) as r_score,
        ntile(5) over (order by trips, household_id)             as f_score,
        ntile(5) over (order by net_sales, household_id)         as m_score,
        ntile(10) over (order by net_sales desc, household_id)   as value_decile,
        sum(net_sales) over (order by net_sales desc, household_id) / sum(net_sales) over () as cumulative_share
    from base
)
select s.*, h.was_contacted, h.has_demographics,
    case
        when recency_days > 56                 then 'Lapsed'
        when recency_days > 28                 then 'At risk'
        when f_score >= 4 and m_score >= 4     then 'Core'
        when m_score >= 4                      then 'Big basket'
        when f_score >= 3 or m_score = 3       then 'Regular'
        else 'Light'
    end as segment
from scored s join dim_household h using (household_id);
