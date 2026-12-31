-- Discount funding and campaign redemption summary using existing warehouse marts.
SELECT
campaign_id,
households_contacted,
products_covered,
redemptions,
redeeming_households,
redemption_rate
FROM mart_campaign_summary
ORDER BY campaign_id;
