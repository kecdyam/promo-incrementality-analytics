-- Discount funding and promotional intensity by department.
WITH dept_discounts AS (
    SELECT
        p.department,
        SUM(f.net_sales) AS net_sales,
        SUM(f.loyalty_discount) AS loyalty_discount,
        SUM(f.coupon_match) AS coupon_match,
        SUM(f.loyalty_discount + f.coupon_match) AS total_discount,
        SUM(f.loyalty_discount + f.coupon_match) / NULLIF(SUM(f.shelf_value), 0) AS discount_rate
    FROM fact_sales AS f
    JOIN dim_product AS p
        USING (product_id)
    GROUP BY p.department
)
SELECT
    department,
    net_sales,
    loyalty_discount,
    coupon_match,
    total_discount,
    discount_rate,
    loyalty_discount / NULLIF(SUM(loyalty_discount) OVER (), 0) AS share_of_loyalty_discount
FROM dept_discounts
ORDER BY net_sales DESC;
