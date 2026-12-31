select r.household_id from fact_coupon_redemption r join dim_campaign c using (campaign_id)
where r.redemption_date not between c.start_date and c.end_date
