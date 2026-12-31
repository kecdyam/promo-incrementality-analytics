"""A small SYNTHETIC shop for tests. No real records and no network. Not used for findings."""

from __future__ import annotations

import dataclasses

import numpy as np
import pandas as pd
import pytest

from promolens import landing, warehouse
from promolens.config import load_settings

HOUSEHOLDS, PRODUCTS = 360, 60


def make_landing(folder) -> None:
    rng = np.random.default_rng(7)
    days = pd.date_range("2017-01-01", "2017-12-31").drop(pd.Timestamp("2017-12-25"))
    ids = np.arange(1, HOUSEHOLDS + 1)
    rate = rng.gamma(3, 0.05, HOUSEHOLDS).clip(0.02, 0.6)
    price = rng.uniform(1, 9, PRODUCTS).round(2)
    rows, basket = [], 30_000_000_000
    for day in days:
        for household in ids[rng.random(HOUSEHOLDS) < rate]:
            basket += 1
            stamp = day + pd.Timedelta(hours=int(rng.integers(7, 23)))
            for product in rng.choice(PRODUCTS, rng.integers(1, 7), replace=False):
                quantity = int(rng.integers(1, 4))
                shelf = price[product] * quantity
                discount = round(shelf * rng.choice([0, 0, 0.1, 0.25]), 2)
                rows.append((str(household), str(household % 5 + 1), str(basket), str(product + 1),
                             float(quantity), round(shelf - discount, 2), discount, 0.0, 0.0,
                             (day - pd.Timestamp("2016-12-26")).days // 7 + 1, stamp))
    sales = pd.DataFrame(rows, columns=[
        "household_id", "store_id", "basket_id", "product_id", "quantity", "sales_value",
        "retail_disc", "coupon_disc", "coupon_match_disc", "week", "transaction_timestamp"])
    landing.write_sales_weeks(sales, folder)

    groups = {c: ids[np.argsort(-(rate + rng.normal(0, 0.15, HOUSEHOLDS)))[:150]] for c in ("1", "2")}
    chosen = groups["1"]
    campaigns = pd.DataFrame({
        "campaign_id": ["1", "2"], "campaign_type": ["Type A", "Type B"],
        "start_date": pd.to_datetime(["2017-06-05", "2017-09-04"]),
        "end_date": pd.to_datetime(["2017-07-16", "2017-10-15"])})
    names = [str(p + 1) for p in range(PRODUCTS)]
    frames = {
        "products": pd.DataFrame({
            "product_id": names, "manufacturer_id": "1",
            "department": np.where(np.arange(PRODUCTS) < 45, "GROCERY", "MEAT"),
            "brand": np.where(np.arange(PRODUCTS) % 3 == 0, "Private", "National"),
            "product_category": [f"CATEGORY {p % 6}" for p in range(PRODUCTS)],
            "product_type": "TYPE", "package_size": "1 CT"}),
        "demographics": pd.DataFrame({"household_id": [str(i) for i in ids[::3]]} | {
            c: "x" for c in ("age", "income", "home_ownership", "marital_status",
                             "household_size", "household_comp", "kids_count")}),
        "campaigns": pd.DataFrame([(c, str(h)) for c in ("1", "2") for h in groups[c]],
                                  columns=["campaign_id", "household_id"]),
        "campaign_descriptions": campaigns,
        "coupons": pd.DataFrame([(str(100 + int(c)), p, c) for c in ("1", "2") for p in names[:10]],
                                columns=["coupon_upc", "product_id", "campaign_id"]),
        "coupon_redemptions": pd.DataFrame({
            "household_id": [str(chosen[0]), str(chosen[1])], "coupon_upc": "101",
            "campaign_id": "1", "redemption_date": pd.to_datetime(["2017-06-10", "2017-06-12"])}),
        "promotions": pd.DataFrame([
            (p, str(s), str(rng.choice(["0", "5"])), str(rng.choice(["0", "A"])), w)
            for p in names for s in range(1, 6) for w in range(1, 54) if rng.random() < 0.3],
            columns=["product_id", "store_id", "display_location", "mailer_location", "week"]),
        "holidays": landing.holiday_calendar(),
    }
    for name, frame in frames.items():
        frame.to_parquet(folder / f"{name}.parquet", index=False)


@pytest.fixture(scope="session")
def base_settings(tmp_path_factory):
    root = tmp_path_factory.mktemp("shop")
    settings = dataclasses.replace(
        load_settings(), data_dir=root / "data", output_dir=root / "outputs", bootstrap_reps=15)
    settings.landing_dir.mkdir(parents=True)
    make_landing(settings.landing_dir)
    return settings


@pytest.fixture(scope="session")
def built(base_settings):
    warehouse.build(base_settings)
    return base_settings


@pytest.fixture
def con(built):
    with warehouse.connect(built, read_only=True) as connection:
        yield connection
