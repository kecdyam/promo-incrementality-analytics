select f.basket_id from fact_sales f
left join dim_product p using (product_id) left join dim_household h using (household_id)
left join dim_store s using (store_id) left join dim_date d using (date_day)
where p.product_id is null or h.household_id is null or s.store_id is null or d.date_day is null
