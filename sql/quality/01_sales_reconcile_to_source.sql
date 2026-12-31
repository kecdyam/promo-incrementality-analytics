-- Rows and dollars in the warehouse match the source file totals for every week.
select l.week_no from etl_week_load l
left join (select week_no, count(*) as n, sum(net_sales) as s from fact_sales group by 1) f using (week_no)
where f.n is distinct from l.rows_loaded or abs(f.s - l.net_sales) > 0.005
