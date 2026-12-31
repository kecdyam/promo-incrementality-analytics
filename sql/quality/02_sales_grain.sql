select household_id, basket_id, product_id from fact_sales
where product_id <> -1 group by all having count(*) > 1
