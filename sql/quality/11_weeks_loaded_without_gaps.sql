select week_no from (select week_no, lag(week_no) over (order by week_no) as previous from etl_week_load)
where week_no - previous <> 1
