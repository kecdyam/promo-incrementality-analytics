"""Source-contract checks that run before anything is loaded."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import duckdb
import pandas as pd

log = logging.getLogger(__name__)


class DataContractError(RuntimeError):
    """At least one critical source check failed."""


@dataclass(frozen=True)
class Check:
    name: str
    severity: str  # "critical" stops the run, "warning" is recorded
    sql: str  # returns one number: the count of offending rows
    reason: str


CHECKS = [
    Check("sales_required_keys", "critical",
          "select count(*) from sales where household_id is null or product_id is null "
          "or store_id is null or basket_id is null or transaction_timestamp is null",
          "Every sales line needs its keys"),
    Check("sales_grain_unique", "critical",
          "select count(*) - count(distinct (household_id, basket_id, product_id)) from sales",
          "One row per household, basket and product"),
    Check("sales_amounts_not_negative", "critical",
          "select count(*) from sales where sales_value < 0 or retail_disc < 0 "
          "or coupon_disc < 0 or coupon_match_disc < 0",
          "Amounts are published as positive numbers"),
    Check("sales_week_has_max_7_days", "critical",
          "select count(*) from (select week from sales group by week "
          "having count(distinct cast(transaction_timestamp as date)) > 7)",
          "Catches a time-zone shift: 8 days in a week means local time was lost"),
    Check("campaign_dates_ordered", "critical",
          "select count(*) from campaign_descriptions where end_date < start_date",
          "Campaign windows must run forwards"),
    Check("contacts_unique", "critical",
          "select count(*) - count(distinct (campaign_id, household_id)) from campaigns",
          "A household is contacted once per campaign"),
    Check("redemption_was_contacted", "critical",
          "select count(*) from coupon_redemptions r anti join campaigns c "
          "using (campaign_id, household_id)",
          "Only contacted households can redeem"),
    Check("sales_product_known", "warning",
          "select count(*) from sales s anti join products p using (product_id)",
          "Loaded against the Unknown product member"),
    Check("sales_zero_quantity", "warning",
          "select count(*) from sales where quantity = 0",
          "Kept for sales value, left out of unit prices"),
    Check("promotions_duplicate_keys", "warning",
          "select count(*) - count(distinct (product_id, store_id, week)) from promotions",
          "Collapsed to one row per product, store and week"),
    Check("coupons_duplicate_keys", "warning",
          "select count(*) - count(distinct (coupon_upc, product_id, campaign_id)) from coupons",
          "Removed when loading the bridge table"),
    Check("household_without_demographics", "warning",
          "select count(*) from (select distinct household_id from sales) s "
          "anti join demographics d using (household_id)",
          "Shown as 'Not supplied', never imputed"),
]

TABLES = ("promotions", "products", "demographics", "campaigns", "campaign_descriptions",
          "coupons", "coupon_redemptions", "holidays")


def validate(landing: Path, raise_on_critical: bool = True) -> pd.DataFrame:
    with duckdb.connect() as con:
        con.execute(f"create view sales as from read_parquet('{landing}/sales/*.parquet')")
        for table in TABLES:
            con.execute(f"create view {table} as from read_parquet('{landing}/{table}.parquet')")
        rows = []
        for check in CHECKS:
            bad = int(con.execute(check.sql).fetchone()[0])
            status = "pass" if bad == 0 else ("FAIL" if check.severity == "critical" else "warn")
            rows.append((check.name, check.severity, status, bad, check.reason))
            log.log(logging.ERROR if status == "FAIL" else logging.INFO,
                    "%-32s %-4s %d rows", check.name, status, bad)
    result = pd.DataFrame(rows, columns=["check", "severity", "status", "rows", "reason"])
    failed = result.loc[result["status"] == "FAIL", "check"].tolist()
    if failed and raise_on_critical:
        raise DataContractError(f"critical source checks failed: {', '.join(failed)}")
    return result
