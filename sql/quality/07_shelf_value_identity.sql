select basket_id from fact_sales
where abs(shelf_value - net_sales - loyalty_discount - coupon_match) > 0.005
