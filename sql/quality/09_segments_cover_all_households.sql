select household_id from (select distinct household_id from fact_sales) f
anti join mart_household_segment s using (household_id)
