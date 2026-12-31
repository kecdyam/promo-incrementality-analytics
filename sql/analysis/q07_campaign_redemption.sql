select campaign_id, campaign_type, start_date, end_date, households_contacted, products_covered,
       redemptions, redeeming_households, round(redemption_rate, 4) as redemption_rate
from mart_campaign_summary order by start_date;
