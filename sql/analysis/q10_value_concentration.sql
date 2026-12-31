select value_decile, count(*) as households, round(sum(net_sales), 0) as net_sales,
       round(sum(net_sales) / sum(sum(net_sales)) over (), 4) as sales_share,
       round(sum(sum(net_sales)) over (order by value_decile) / sum(sum(net_sales)) over (), 4) as cumulative_share,
       round(avg(discount_rate), 4) as average_discount_rate
from mart_household_segment group by value_decile order by value_decile;
