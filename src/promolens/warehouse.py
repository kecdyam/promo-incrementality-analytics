"""Build the DuckDB star schema. Sales load incrementally, one retail week at a time."""

from __future__ import annotations

import logging
import re
from pathlib import Path

import duckdb

from promolens.config import Settings
from promolens.log import step

log = logging.getLogger(__name__)


class QualityError(RuntimeError):
    """A warehouse quality test returned offending rows."""


def connect(settings: Settings, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    settings.warehouse_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(settings.warehouse_path), read_only=read_only)


def render(sql: str, **values: object) -> str:
    """Fill ${name} placeholders; an unknown placeholder is an error."""
    return re.sub(r"\$\{(\w+)\}", lambda m: str(values[m.group(1)]), sql)


def run_file(con: duckdb.DuckDBPyConnection, path: Path, **values: object) -> None:
    con.execute(render(path.read_text(encoding="utf-8"), **values))


def available_weeks(landing: Path) -> list[int]:
    return sorted(int(p.stem.split("_")[1]) for p in (landing / "sales").glob("week_*.parquet"))


def load_sales(
    con: duckdb.DuckDBPyConnection,
    settings: Settings,
    through_week: int | None = None,
    reload_weeks: set[int] | None = None,
) -> list[int]:
    """Load weeks past the watermark, plus any asked for again. Each week is one transaction."""
    watermark = con.execute("select coalesce(max(week_no), 0) from etl_week_load").fetchone()[0]
    reload_weeks = reload_weeks or set()
    todo = [
        week for week in available_weeks(settings.landing_dir)
        if (week > watermark or week in reload_weeks)
        and (through_week is None or week <= through_week)
    ]
    script = settings.sql_dir / "warehouse" / "20_load_sales_week.sql"
    for week in todo:
        source = settings.landing_dir / "sales" / f"week_{week:02d}.parquet"
        con.execute("begin")
        try:
            run_file(con, script, week=week, source=source.as_posix())
            con.execute("commit")
        except Exception:
            con.execute("rollback")
            raise
    log.info("watermark was week %d; loaded %d week(s)", watermark, len(todo))
    return todo


def run_quality(con: duckdb.DuckDBPyConnection, sql_dir: Path) -> dict[str, int]:
    """Each file selects offending rows, so an empty result is a pass."""
    results = {}
    for path in sorted((sql_dir / "quality").glob("*.sql")):
        query = path.read_text(encoding="utf-8").strip().rstrip(";")
        results[path.stem] = int(con.execute(f"select count(*) from ({query}) q").fetchone()[0])
        log.info("%-42s %s", path.stem, "pass" if results[path.stem] == 0 else "FAIL")
    failed = [name for name, bad in results.items() if bad]
    if failed:
        raise QualityError(f"warehouse quality tests failed: {', '.join(failed)}")
    return results


def build(settings: Settings, through_week: int | None = None, full_refresh: bool = False,
          reload_weeks: set[int] | None = None) -> list[int]:
    if full_refresh:
        settings.warehouse_path.unlink(missing_ok=True)
    sql, landing = settings.sql_dir, settings.landing_dir.as_posix()
    with connect(settings) as con:
        with step(log, "schema and staging"):
            run_file(con, sql / "warehouse" / "00_schema.sql")
            run_file(con, sql / "staging" / "01_views.sql", landing=landing)
        with step(log, "dimensions"):
            run_file(con, sql / "warehouse" / "10_dimensions.sql")
        with step(log, "incremental sales load"):
            loaded = load_sales(con, settings, through_week, reload_weeks)
        with step(log, "campaign and promotion facts"):
            run_file(con, sql / "warehouse" / "30_campaign_facts.sql")
        for path in sorted((sql / "marts").glob("*.sql")):
            with step(log, f"mart {path.stem}"):
                run_file(con, path)
        with step(log, "quality tests"):
            run_quality(con, sql)
    return loaded
