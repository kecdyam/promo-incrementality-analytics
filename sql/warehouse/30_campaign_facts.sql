create or replace table fact_campaign_contact as
select campaign_id, household_id from stg_contacts;

create or replace table fact_coupon_redemption as
select campaign_id, household_id, coupon_upc, redemption_date from stg_redemptions;

create or replace table bridge_campaign_product as
select distinct campaign_id, product_id from stg_coupons;

-- 20.9M feed rows collapse to one row per product, store and week.
create or replace table fact_promotion as
select product_id, store_id, week_no,
       bool_or(on_display) as on_display, bool_or(in_mailer) as in_mailer
from stg_promotions
group by all;
