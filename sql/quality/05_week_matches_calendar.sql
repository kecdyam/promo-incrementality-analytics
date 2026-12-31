-- The source week number and the calendar must agree after the time-zone fix.
select f.date_day from fact_sales f join dim_date d using (date_day)
where f.week_no is distinct from d.week_no
