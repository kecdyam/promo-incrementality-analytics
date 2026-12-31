-- Which sizeable categories lost sales, and was it volume, price or range?
select department, product_category, round(sales_first_25wk, 0) as sales_first_25wk,
       round(sales_second_25wk, 0) as sales_second_25wk, round(sales_change, 0) as sales_change,
       round(sales_change / sales_first_25wk, 4) as pct_change,
       round(volume_effect, 0) as volume_effect, round(price_effect, 0) as price_effect,
       round(range_effect, 0) as range_effect,
       case greatest(abs(volume_effect), abs(price_effect), abs(range_effect))
            when abs(volume_effect) then 'Volume' when abs(price_effect) then 'Price' else 'Range' end as main_driver
from mart_category_halves
where sales_first_25wk >= 5000
qualify row_number() over (order by sales_change) <= 20
order by sales_change;
