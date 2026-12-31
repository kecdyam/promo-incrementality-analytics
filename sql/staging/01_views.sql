-- Typed views over the landing files. Text IDs become integers once, here.
create or replace view stg_products as
select
    cast(product_id as integer)                       as product_id,
    cast(manufacturer_id as integer)                  as manufacturer_id,
    coalesce(nullif(trim(department), ''), 'UNKNOWN') as department,
    coalesce(brand, 'Unknown')                        as brand,
    coalesce(product_category, 'UNCLASSIFIED')        as product_category,
    coalesce(product_type, 'UNCLASSIFIED')            as product_type,
    package_size
from read_parquet('${landing}/products.parquet');

create or replace view stg_demographics as
select cast(household_id as integer) as household_id, * exclude (household_id)
from read_parquet('${landing}/demographics.parquet');

create or replace view stg_campaigns as
select
    cast(campaign_id as integer) as campaign_id,
    campaign_type,
    cast(start_date as date)     as start_date,
    cast(end_date as date)       as end_date
from read_parquet('${landing}/campaign_descriptions.parquet');

create or replace view stg_contacts as
select cast(campaign_id as integer) as campaign_id, cast(household_id as integer) as household_id
from read_parquet('${landing}/campaigns.parquet');

create or replace view stg_coupons as
select distinct
    cast(campaign_id as integer) as campaign_id,
    cast(coupon_upc as bigint)   as coupon_upc,
    cast(product_id as integer)  as product_id
from read_parquet('${landing}/coupons.parquet');

create or replace view stg_redemptions as
select
    cast(household_id as integer) as household_id,
    cast(campaign_id as integer)  as campaign_id,
    cast(coupon_upc as bigint)    as coupon_upc,
    cast(redemption_date as date) as redemption_date
from read_parquet('${landing}/coupon_redemptions.parquet');

create or replace view stg_promotions as
select
    cast(product_id as integer)       as product_id,
    cast(store_id as integer)         as store_id,
    cast(week as smallint)            as week_no,
    display_location is distinct from '0' as on_display,
    mailer_location is distinct from '0'  as in_mailer
from read_parquet('${landing}/promotions.parquet');

create or replace view stg_holidays as
select cast(holiday_date as date) as holiday_date, string_agg(holiday_name, ' / ') as holiday_name
from read_parquet('${landing}/holidays.parquet')
group by all;

create or replace view stg_sales_all as
select household_id, store_id, product_id, transaction_timestamp
from read_parquet('${landing}/sales/*.parquet');
