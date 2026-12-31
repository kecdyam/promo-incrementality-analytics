-- The comparison a campaign report usually shows. It is descriptive, not causal.
select case when h.was_contacted then 'Contacted at least once' else 'Never contacted' end as household_group,
       count(*) as households, round(avg(s.net_sales), 2) as sales_per_household,
       round(median(s.net_sales), 2) as median_sales, round(avg(s.trips), 1) as trips_per_household
from mart_household_segment s join dim_household h using (household_id)
group by all order by sales_per_household desc;
