select product_category from mart_category_halves
where abs(sales_change - volume_effect - price_effect - range_effect) > 0.01
