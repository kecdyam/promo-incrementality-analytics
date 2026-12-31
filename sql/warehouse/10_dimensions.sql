-- Dimensions are small, so they are rebuilt on every run.
delete from dim_date;
insert into dim_date
with days as (
    select cast(d as date) as date_day
    from generate_series(date '2016-11-01', date '2018-03-31', interval 1 day) t(d)
)
select
    date_day,
    -- Retail weeks run Monday to Sunday; 1 January 2017 is a one-day week 1.
    case when year(date_day) = 2017
         then cast(floor(date_diff('day', date '2016-12-26', date_day) / 7) as integer) + 1 end,
    cast(date_trunc('week', date_day) as date),
    cast(date_trunc('month', date_day) as date),
    month(date_day), strftime(date_day, '%b %Y'), quarter(date_day),
    isodow(date_day), strftime(date_day, '%a'), isodow(date_day) >= 6,
    h.holiday_name,
    false  -- set below, once week_no exists
from days left join stg_holidays h on h.holiday_date = date_day;
update dim_date set is_full_week = coalesce(week_no between 2 and 52, false);

delete from dim_product;
insert into dim_product
select product_id, manufacturer_id, department, brand, product_category, product_type, package_size,
       -- Fuel and miscellaneous lines record cents or volume in quantity, not items.
       department not in ('FUEL', 'MISCELLANEOUS', 'UNKNOWN')
from stg_products
union all
select -1, null, 'UNKNOWN', 'Unknown', 'UNCLASSIFIED', 'UNCLASSIFIED', null, false;

delete from dim_household;
insert into dim_household
with ids as (
    select cast(household_id as integer) as household_id from stg_sales_all
    union select household_id from stg_demographics
    union select household_id from stg_contacts
)
select
    i.household_id,
    coalesce(d.age, 'Not supplied'), coalesce(d.income, 'Not supplied'),
    coalesce(d.home_ownership, 'Not supplied'), coalesce(d.marital_status, 'Not supplied'),
    coalesce(d.household_size, 'Not supplied'), coalesce(d.household_comp, 'Not supplied'),
    coalesce(d.kids_count, 'Not supplied'),
    d.household_id is not null,
    exists (select 1 from stg_contacts c where c.household_id = i.household_id)
from ids i left join stg_demographics d using (household_id);

delete from dim_store;
insert into dim_store
select s.store_id, p.store_id is not null
from (select distinct cast(store_id as integer) as store_id from stg_sales_all) s
left join (select distinct store_id from stg_promotions) p using (store_id);

delete from dim_campaign;
insert into dim_campaign
select c.campaign_id, 'Campaign ' || lpad(cast(c.campaign_id as varchar), 2, '0'), c.campaign_type,
       c.start_date, c.end_date, date_diff('day', c.start_date, c.end_date) + 1,
       count(k.household_id)
from stg_campaigns c left join stg_contacts k using (campaign_id)
group by all;
