create or replace table mart_campaign_summary as
with redeemed as (
    select campaign_id, count(*) as redemptions, count(distinct household_id) as redeeming_households
    from fact_coupon_redemption group by campaign_id
),
products as (select campaign_id, count(*) as products_covered from bridge_campaign_product group by campaign_id)
select c.*, coalesce(p.products_covered, 0) as products_covered,
       coalesce(r.redemptions, 0) as redemptions,
       coalesce(r.redeeming_households, 0) as redeeming_households,
       coalesce(r.redeeming_households, 0) / nullif(c.households_contacted, 0) as redemption_rate
from dim_campaign c left join redeemed r using (campaign_id) left join products p using (campaign_id);
