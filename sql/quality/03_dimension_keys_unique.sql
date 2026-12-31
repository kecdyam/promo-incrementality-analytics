select 'product' as d, product_id as k from dim_product group by 2 having count(*) > 1
union all select 'household', household_id from dim_household group by 2 having count(*) > 1
union all select 'store', store_id from dim_store group by 2 having count(*) > 1
union all select 'campaign', campaign_id from dim_campaign group by 2 having count(*) > 1
union all select 'date', cast(strftime(date_day, '%Y%m%d') as integer) from dim_date group by 2 having count(*) > 1
