-- Idempotent load of one retail week: remove it, insert it, record it.
delete from fact_sales where week_no = ${week};

insert into fact_sales
select
    cast(s.week as smallint),
    cast(s.transaction_timestamp as date),
    hour(s.transaction_timestamp),
    cast(s.basket_id as bigint),
    cast(s.household_id as integer),
    cast(s.store_id as integer),
    coalesce(p.product_id, -1),
    cast(s.quantity as integer),
    s.sales_value,
    s.retail_disc,
    s.coupon_disc,
    s.coupon_match_disc,
    -- Regular shelf value: what the retailer received plus the discounts it funded.
    s.sales_value + s.retail_disc + s.coupon_match_disc
from read_parquet('${source}') s
left join dim_product p on p.product_id = cast(s.product_id as integer);

delete from etl_week_load where week_no = ${week};
-- Totals come from the source file, not the table, so the quality test is a real reconciliation.
insert into etl_week_load
select ${week}, count(*), sum(sales_value), current_localtimestamp() from read_parquet('${source}');
