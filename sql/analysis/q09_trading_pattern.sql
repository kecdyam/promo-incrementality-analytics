select d.day_of_week, d.day_name, f.sale_hour, round(sum(f.net_sales), 0) as net_sales,
       count(distinct f.basket_id) as trips,
       round(sum(f.net_sales) / count(distinct f.basket_id), 2) as sales_per_trip
from fact_sales f join dim_date d using (date_day)
group by all order by 1, 3;
