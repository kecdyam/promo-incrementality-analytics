"""Write docs/DATA_DICTIONARY.md from the warehouse. Fails if a column has no description."""

from __future__ import annotations

from promolens import warehouse
from promolens.config import PROJECT_ROOT, load_settings

COMMON = {
    "household_id": "Household key", "product_id": "Product key; -1 is the Unknown member",
    "store_id": "Store key", "campaign_id": "Campaign key", "basket_id": "One shopping trip",
    "date_day": "Store-local calendar day", "week_no": "Retail week, 1 to 53, Monday to Sunday",
    "week_start": "Monday of the week", "month_start": "First day of the month",
    "net_sales": "Dollars received by the retailer", "shelf_value": "Net sales plus retailer-funded discounts",
    "loyalty_discount": "Loyalty-price discount, paid by the retailer",
    "coupon_match": "Retailer's match of a manufacturer coupon",
    "manufacturer_coupon": "Coupon value paid by the manufacturer", "trips": "Distinct baskets",
    "department": "Store department", "product_category": "Product category", "brand": "National or Private",
    "was_contacted": "Received at least one campaign", "campaign_type": "Type A, B or C from the source",
    "start_date": "First day of the campaign", "end_date": "Last day of the campaign",
    "households_contacted": "Households sent the campaign", "campaign_name": "Display name",
    "duration_days": "Days from start to end, inclusive", "holiday_name": "US holiday, if any",
    "has_demographics": "Demographics were supplied", "is_full_week": "False for partial weeks 1 and 53",
    "coupon_upc": "Coupon code",
}
TABLES = {
    "dim_date": ("One row per day, 1 Nov 2016 to 31 Mar 2018", {
        "month_no": "Month number", "month_name": "Month label", "quarter_no": "Calendar quarter",
        "day_of_week": "1 = Monday", "day_name": "Day label", "is_weekend": "Saturday or Sunday"}),
    "dim_household": ("One row per household", {
        c: "From the source; 'Not supplied' when missing" for c in (
            "age", "income", "home_ownership", "marital_status", "household_size",
            "household_comp", "kids_count")}),
    "dim_product": ("One row per product, plus Unknown", {
        "manufacturer_id": "Manufacturer key", "product_type": "Most detailed product group",
        "package_size": "Pack size text", "has_unit_quantity": "Quantity counts items (false for fuel)"}),
    "dim_store": ("One row per store", {"has_promotion_feed": "Store appears in the promotion feed"}),
    "dim_campaign": ("One row per campaign", {}),
    "fact_sales": ("One row per household, basket and product", {
        "sale_hour": "Store-local hour, 0 to 23", "quantity": "Units; not items for fuel"}),
    "fact_promotion": ("One row per product, store and week in the feed", {
        "on_display": "On an in-store display", "in_mailer": "In the weekly mailer"}),
    "fact_campaign_contact": ("One row per household and campaign", {}),
    "fact_coupon_redemption": ("One row per coupon redeemed", {"redemption_date": "Day redeemed"}),
    "bridge_campaign_product": ("Products covered by each campaign's coupons", {}),
    "etl_week_load": ("One row per loaded week; totals come from the source file", {
        "rows_loaded": "Rows in the source file", "loaded_at": "When the week was loaded"}),
    "mart_weekly_performance": ("One row per retail week", {
        "active_households": "Households with a trip", "net_sales_4wk_avg": "Average of this and 3 earlier weeks"}),
    "mart_household_month": ("One row per household and month since first seen", {
        "cohort_month": "Month first seen", "months_since_first": "0 = first month",
        "is_active": "Shopped in the month"}),
    "mart_household_segment": ("One row per household at year end", {
        "recency_days": "Days since last trip at 31 Dec 2017",
        "discount_rate": "Retailer discount / shelf value",
        "private_label_share": "Share of sales on private label", "r_score": "Recency quintile, 5 = recent",
        "f_score": "Frequency quintile, 5 = most trips", "m_score": "Value quintile, 5 = most sales",
        "value_decile": "1 = highest sales", "cumulative_share": "Running share of sales",
        "segment": "Core, Big basket, Regular, Light, At risk or Lapsed"}),
    "mart_category_halves": ("One row per category", {
        "sales_first_25wk": "Weeks 2 to 26", "sales_second_25wk": "Weeks 27 to 51",
        "sales_change": "Second minus first", "volume_effect": "Change from units",
        "price_effect": "Change from price paid", "range_effect": "Products sold in only one half"}),
    "mart_campaign_panel": ("One row per campaign, household and week with a purchase", {
        "relative_week": "0 = first 7 days of the campaign",
        "promoted_sales": "Sales of products covered by the campaign"}),
    "mart_campaign_summary": ("One row per campaign", {
        "products_covered": "Products with a coupon", "redemptions": "Coupons redeemed",
        "redeeming_households": "Households that redeemed", "redemption_rate": "Redeeming / contacted"}),
    "mart_product_week": ("One row per product and week, products sold in 40+ weeks", {
        "units": "Units sold", "net_price": "Average price received", "shelf_price": "Average regular price",
        "display_share": "Share of feed stores displaying it", "mailer_share": "Share with it in the mailer"}),
}


def main() -> None:
    lines = ["# Data dictionary", "", "*Generated by `python scripts/build_data_dictionary.py`.*", ""]
    with warehouse.connect(load_settings(), read_only=True) as con:
        actual = {r[0] for r in con.execute(
            "select table_name from information_schema.tables where table_type = 'BASE TABLE'").fetchall()}
        if actual != set(TABLES):
            raise SystemExit(f"tables without a description: {actual ^ set(TABLES)}")
        for table, (grain, own) in TABLES.items():
            count = con.execute(f"select count(*) from {table}").fetchone()[0]
            lines += [f"## {table}", "", f"{grain}. {count:,} rows.", "",
                      "| Column | Type | Meaning |", "|---|---|---|"]
            for name, kind, *_ in con.execute(f"describe {table}").fetchall():
                lines.append(f"| {name} | {kind.lower()} | {own[name] if name in own else COMMON[name]} |")
            lines.append("")
    (PROJECT_ROOT / "docs" / "DATA_DICTIONARY.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
