-- Which customer segments produce the revenue, and at what discount?
select segment, count(*) as households,
       round(count(*) / sum(count(*)) over (), 4) as household_share,
       round(sum(net_sales), 0) as net_sales,
       round(sum(net_sales) / sum(sum(net_sales)) over (), 4) as sales_share,
       round(avg(net_sales), 0) as sales_per_household,
       round(median(trips), 0) as median_trips,
       round(sum(net_sales * discount_rate) / sum(net_sales), 4) as discount_rate,
       round(avg(cast(was_contacted as integer)), 4) as contacted_share
from mart_household_segment group by segment order by net_sales desc;
