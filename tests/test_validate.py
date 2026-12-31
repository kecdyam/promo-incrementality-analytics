import shutil

import pandas as pd
import pytest

from promolens.validate import DataContractError, validate


@pytest.fixture
def copy(base_settings, tmp_path):
    return shutil.copytree(base_settings.landing_dir, tmp_path / "landing")


def test_clean_landing_passes(base_settings):
    result = validate(base_settings.landing_dir)
    assert "FAIL" not in set(result["status"])


def test_time_zone_shift_is_caught(copy):
    path = copy / "sales" / "week_10.parquet"
    frame = pd.read_parquet(path)
    late = frame["transaction_timestamp"].dt.hour >= 19
    frame.loc[late, "transaction_timestamp"] += pd.Timedelta(hours=5)
    frame.to_parquet(path, index=False)
    with pytest.raises(DataContractError, match="sales_week_has_max_7_days"):
        validate(copy)


def test_duplicate_sales_line_is_caught(copy):
    path = copy / "sales" / "week_10.parquet"
    frame = pd.read_parquet(path)
    pd.concat([frame, frame.head(1)]).to_parquet(path, index=False)
    with pytest.raises(DataContractError, match="sales_grain_unique"):
        validate(copy)


def test_unknown_product_is_a_warning_only(copy):
    products = pd.read_parquet(copy / "products.parquet")
    products.iloc[1:].to_parquet(copy / "products.parquet", index=False)
    result = validate(copy).set_index("check")
    assert result.loc["sales_product_known", "status"] == "warn"
