-- Star schema. Keys are enforced by sql/quality tests instead of constraints, because
-- DuckDB primary-key indexes slow bulk loads and are not used to speed up analytic joins.
create table if not exists dim_date (
    date_day date, week_no smallint, week_start date, month_start date, month_no tinyint,
    month_name varchar, quarter_no tinyint, day_of_week tinyint, day_name varchar,
    is_weekend boolean, holiday_name varchar, is_full_week boolean
);
create table if not exists dim_household (
    household_id integer, age varchar, income varchar, home_ownership varchar,
    marital_status varchar, household_size varchar, household_comp varchar, kids_count varchar,
    has_demographics boolean, was_contacted boolean
);
create table if not exists dim_product (
    product_id integer, manufacturer_id integer, department varchar, brand varchar,
    product_category varchar, product_type varchar, package_size varchar, has_unit_quantity boolean
);
create table if not exists dim_store (store_id integer, has_promotion_feed boolean);
create table if not exists dim_campaign (
    campaign_id integer, campaign_name varchar, campaign_type varchar, start_date date,
    end_date date, duration_days integer, households_contacted integer
);
create table if not exists fact_sales (
    week_no smallint, date_day date, sale_hour tinyint, basket_id bigint, household_id integer,
    store_id integer, product_id integer, quantity integer, net_sales decimal(12, 2),
    loyalty_discount decimal(12, 2), manufacturer_coupon decimal(12, 2),
    coupon_match decimal(12, 2), shelf_value decimal(12, 2)
);
create table if not exists etl_week_load (
    week_no smallint, rows_loaded bigint, net_sales decimal(14, 2), loaded_at timestamp
);
