-- Known fact about the source: no store traded on 25 December.
select date_day from fact_sales where date_day = date '2017-12-25'
