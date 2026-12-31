"""Convert R source files to typed Parquet, one sales file per retail week."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import holidays
import pandas as pd
import pyreadr

from promolens.config import Settings

log = logging.getLogger(__name__)

STORE_TIMEZONE = "America/New_York"
CALENDAR_START, CALENDAR_END = "2016-11-01", "2018-03-31"


def read_r(path: Path) -> pd.DataFrame:
    return next(iter(pyreadr.read_r(str(path)).values()))


def localise_timestamps(frame: pd.DataFrame) -> pd.DataFrame:
    """Turn UTC instants into store-local time.

    R stores POSIXct as UTC seconds and pyreadr drops the time-zone label. Used as they
    are, evening shopping moves to the next day (and retail weeks appear to have 8 days).
    """
    out = frame.copy()
    local = out["transaction_timestamp"].dt.tz_localize("UTC").dt.tz_convert(STORE_TIMEZONE)
    out["transaction_timestamp"] = local.dt.tz_localize(None)
    return out


def _write(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)


def write_sales_weeks(sales: pd.DataFrame, landing: Path) -> list[int]:
    folder = landing / "sales"
    shutil.rmtree(folder, ignore_errors=True)
    weeks = []
    for week, part in sales.groupby("week", sort=True):
        _write(part, folder / f"week_{int(week):02d}.parquet")
        weeks.append(int(week))
    return weeks


def holiday_calendar() -> pd.DataFrame:
    us = holidays.country_holidays("US", years=[2016, 2017, 2018])
    frame = pd.DataFrame(sorted(us.items()), columns=["holiday_date", "holiday_name"])
    return frame.astype({"holiday_name": "string"})


def build_landing(settings: Settings) -> list[int]:
    raw, landing = settings.raw_dir, settings.landing_dir
    sales = localise_timestamps(read_r(raw / "transactions.rds"))
    weeks = write_sales_weeks(sales, landing)
    _write(read_r(raw / "promotions.rds"), landing / "promotions.parquet")
    for name in (
        "products", "demographics", "campaigns",
        "campaign_descriptions", "coupons", "coupon_redemptions",
    ):
        frame = read_r(raw / f"{name}.rda")
        for column in frame.columns:
            if column.endswith("_date"):
                frame[column] = pd.to_datetime(frame[column])
            elif isinstance(frame[column].dtype, pd.CategoricalDtype):
                frame[column] = frame[column].astype("string")
        _write(frame, landing / f"{name}.parquet")
    _write(holiday_calendar(), landing / "holidays.parquet")
    log.info("landed %d sales lines in %d weekly files", len(sales), len(weeks))
    return weeks
