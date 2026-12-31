-- Descriptive check: coupon campaign contacts and redemptions by household segment.
-- Note: redemption is self-selected and not a causal lift estimate.
WITH segment_map AS (
    SELECT
        household_key,
        segment
    FROM marts_household_segment
)
SELECT
    COALESCE(s.segment, 'Unknown') AS segment,
    COUNT(*) AS contact_rows,
    COUNT(DISTINCT c.household_key) AS contacted_households,
    SUM(CASE WHEN COALESCE(c.redeemed_flag, 0) = 1 THEN 1 ELSE 0 END) AS redeemed_rows,
    ROUND(
        100.0 * SUM(CASE WHEN COALESCE(c.redeemed_flag, 0) = 1 THEN 1 ELSE 0 END)
        / NULLIF(COUNT(*), 0),
        1
    ) AS redemption_rate_pct
FROM mart_campaign_contacts AS c
LEFT JOIN segment_map AS s
    ON c.household_key = s.household_key
GROUP BY 1
ORDER BY contact_rows DESC;
