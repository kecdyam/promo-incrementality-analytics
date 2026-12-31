import dataclasses
import shutil

import pandas as pd
import pytest

from promolens import warehouse


@pytest.fixture
def fresh(base_settings, tmp_path):
    shutil.copytree(base_settings.landing_dir, tmp_path / "data" / "landing")
    return dataclasses.replace(base_settings, data_dir=tmp_path / "data")


def snapshot(settings):
    with warehouse.connect(settings, read_only=True) as con:
        return con.execute("select week_no, count(*), sum(net_sales), sum(shelf_value) "
                           "from fact_sales group by 1 order by 1").fetchall()


def test_incremental_load_equals_full_load(built, fresh):
    assert warehouse.build(fresh, through_week=30) == list(range(1, 31))
    assert warehouse.build(fresh) == list(range(31, 54))
    assert snapshot(fresh) == snapshot(built)


def test_second_run_loads_nothing_and_changes_nothing(fresh):
    warehouse.build(fresh)
    before = snapshot(fresh)
    assert warehouse.build(fresh) == []
    assert snapshot(fresh) == before


def test_late_correction_replaces_one_week(fresh):
    warehouse.build(fresh)
    path = fresh.landing_dir / "sales" / "week_20.parquet"
    frame = pd.read_parquet(path).iloc[5:]
    frame.to_parquet(path, index=False)
    assert warehouse.build(fresh, reload_weeks={20}) == [20]
    assert dict((row[0], row[1]) for row in snapshot(fresh))[20] == len(frame)


def test_quality_failure_stops_the_build(fresh):
    warehouse.build(fresh)
    with warehouse.connect(fresh) as con:
        con.execute("insert into fact_sales select * from fact_sales limit 1")
        with pytest.raises(warehouse.QualityError, match="02_sales_grain"):
            warehouse.run_quality(con, fresh.sql_dir)


def test_failed_week_rolls_back(fresh):
    warehouse.build(fresh, through_week=5)
    (fresh.landing_dir / "sales" / "week_06.parquet").write_bytes(b"broken")
    with pytest.raises(Exception, match="(?i)parquet|magic"):
        warehouse.build(fresh)
    assert [row[0] for row in snapshot(fresh)] == [1, 2, 3, 4, 5]


def test_every_analysis_query_returns_rows(con, built):
    for path in sorted((built.sql_dir / "analysis").glob("*.sql")):
        rows = con.execute(path.read_text()).fetchall()
        assert rows or path.stem in ("q03_declining_categories", "q08_store_performance"), path.stem


def test_revenue_bridge_explains_the_whole_change(con, built):
    bridge = con.execute((built.sql_dir / "analysis" / "q01_revenue_bridge.sql").read_text()).df()
    change = bridge["sales_last"].iloc[0] - bridge["sales_first"].iloc[0]
    assert bridge["sales_effect"].sum() == pytest.approx(change, abs=3)


def test_retention_starts_at_100_percent(con, built):
    cohort = con.execute((built.sql_dir / "analysis" / "q04_cohort_retention.sql").read_text()).df()
    assert (cohort.loc[cohort["months_since_first"] == 0, "retention"] == 1).all()
    assert cohort["retention"].between(0, 1).all()


def test_missing_placeholder_is_an_error():
    assert warehouse.render("a ${x}", x=1) == "a 1"
    with pytest.raises(KeyError):
        warehouse.render("${missing}")
