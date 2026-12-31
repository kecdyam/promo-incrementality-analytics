"""Run every analysis and save the tables, results.json and Power BI extracts."""

from __future__ import annotations

import json
import logging
import shutil

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

from promolens import warehouse
from promolens.config import Settings
from promolens.log import step
from promolens.stats import churn, experiment, forecast, incrementality, pricing

log = logging.getLogger(__name__)

MIN_CONTACTS = 100
DATA_START, DATA_END = pd.Timestamp("2017-01-01"), pd.Timestamp("2018-01-01")
MARGIN_SCENARIOS = (0.20, 0.25, 0.30)

BI_QUERIES = {
    "dim_date": "select * from dim_date where year(date_day) = 2017 order by date_day",
    "dim_household": """
        select h.*, s.segment, s.value_decile, cast(s.recency_days as integer) as recency_days,
               m.cohort_month
        from dim_household h
        left join mart_household_segment s using (household_id)
        left join (select distinct household_id, cohort_month from mart_household_month) m
            using (household_id) order by household_id""",
    "dim_product": "select * from dim_product order by product_id",
    "dim_store": "select * from dim_store order by store_id",
    "dim_campaign": "select * from dim_campaign order by campaign_id",
    "fact_sales": """
        select * exclude (week_no) replace (cast(net_sales as double) as net_sales,
            cast(loyalty_discount as double) as loyalty_discount,
            cast(manufacturer_coupon as double) as manufacturer_coupon,
            cast(coupon_match as double) as coupon_match, cast(shelf_value as double) as shelf_value)
        from fact_sales order by date_day, basket_id, product_id""",
    "fact_campaign_contact": "select * from fact_campaign_contact order by all",
    "fact_coupon_redemption": "select * from fact_coupon_redemption order by all",
}


def _records(frame: pd.DataFrame) -> list[dict]:
    return json.loads(frame.to_json(orient="records", date_format="iso", double_precision=6))


def run_sql_analysis(con: duckdb.DuckDBPyConnection, settings: Settings) -> dict[str, pd.DataFrame]:
    return {
        path.stem: con.execute(path.read_text(encoding="utf-8")).df()
        for path in sorted((settings.sql_dir / "analysis").glob("*.sql"))
    }


def _window_fits(start: pd.Timestamp, pre_weeks: int) -> bool:
    return (start - pd.Timedelta(weeks=pre_weeks) >= DATA_START
            and start + pd.Timedelta(weeks=incrementality.POST_WEEKS) <= DATA_END)


def run_incrementality(
    con: duckdb.DuckDBPyConnection, settings: Settings
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Per-campaign effects, pooled effects, covariate balance and the test design table."""
    inc = incrementality
    panel, contacts, campaigns, households = (
        con.execute(f"select * from {t} order by all").df()
        for t in ("mart_campaign_panel", "fact_campaign_contact", "dim_campaign", "dim_household"))
    large = campaigns[campaigns["households_contacted"] >= MIN_CONTACTS].sort_values("start_date")
    frames: dict[tuple[int, int, int], pd.DataFrame] = {}
    for pre_weeks in inc.HISTORY_BLOCKS:
        for campaign in large.itertuples():
            for offset in (0, inc.PLACEBO_OFFSET):
                start = pd.Timestamp(campaign.start_date) + pd.Timedelta(weeks=offset)
                if _window_fits(start, pre_weeks):
                    frames[pre_weeks, campaign.campaign_id, offset] = inc.household_frame(
                        panel, contacts, campaigns, households,
                        campaign.campaign_id, offset, pre_weeks)

    rows = []
    kind = large.set_index("campaign_id")["campaign_type"]
    for (pre_weeks, campaign_id, offset), frame in frames.items():
        if pre_weeks != inc.PRE_WEEKS or offset != 0:
            continue
        effect = inc.estimate(frame)
        matched, matched_se = inc.match_estimate(frame)
        treated = frame["treated"]
        rows.append({
            "campaign_id": campaign_id, "campaign_type": kind[campaign_id],
            "treated": effect.treated, "effective_controls": effect.effective_controls,
            "baseline_weekly_spend": effect.baseline,
            "raw_gap": frame.loc[treated, "post_spend"].mean() - frame.loc[~treated, "post_spend"].mean(),
            "effect": effect.att, "se": effect.se, "ci_low": effect.ci[0], "ci_high": effect.ci[1],
            "p_value": effect.p_value, "matched_effect": matched, "matched_se": matched_se,
        })
    effects = pd.DataFrame(rows)
    effects["p_adjusted"] = inc.benjamini_hochberg(effects["p_value"])

    # Pool only campaigns that have both a real and a placebo window under the long history,
    # so every row of the pooled table describes the same campaigns.
    shared = [c for c in large["campaign_id"]
              if all((inc.PRE_WEEKS, c, o) in frames for o in (0, inc.PLACEBO_OFFSET))]
    groups = {"All": shared, "Type A": [c for c in shared if kind[c] == "Type A"],
              "Type B and C": [c for c in shared if kind[c] != "Type A"]}
    pooled = []
    for pre_weeks in inc.HISTORY_BLOCKS:
        for group, members in groups.items():
            for offset in (0, inc.PLACEBO_OFFSET):
                chosen = [frames[pre_weeks, c, offset] for c in members]
                outcomes = ["change"]
                if pre_weeks == inc.PRE_WEEKS and offset == 0:
                    outcomes += ["trips_change", "promoted_change"]
                for outcome in outcomes:
                    point, se, draws = inc.pooled_bootstrap(
                        chosen, settings.bootstrap_reps, settings.random_seed, outcome)
                    treated_rows = pd.concat([f[f["treated"]] for f in chosen])
                    raw = sum(f["treated"].sum() * (f.loc[f["treated"], "post_spend"].mean()
                              - f.loc[~f["treated"], "post_spend"].mean()) for f in chosen)
                    pooled.append({
                        "history_weeks": pre_weeks, "group": group,
                        "window": "actual" if offset == 0 else "placebo", "outcome": outcome,
                        "campaigns": len(members), "contacts": len(treated_rows),
                        "baseline_weekly_spend": treated_rows["pre_spend"].mean(),
                        "raw_gap": raw / len(treated_rows),
                        "effect": point, "se": se,
                        "ci_low": float(np.quantile(draws, 0.025)),
                        "ci_high": float(np.quantile(draws, 0.975)),
                        "p_value": float(2 * stats.norm.sf(abs(point / se))),
                    })
    largest = int(large.sort_values("households_contacted").iloc[-1]["campaign_id"])
    frame = frames[inc.PRE_WEEKS, largest, 0]
    balance = pd.DataFrame({
        "campaign_id": largest,
        "before": inc.standardised_gaps(frame),
        "after": inc.standardised_gaps(frame, inc.balance_weights(frame)),
    }).rename_axis("covariate").reset_index()
    return effects, pd.DataFrame(pooled), balance, experiment.design_table(frame)


def break_even(pooled: pd.DataFrame) -> pd.DataFrame:
    """Most a contact could cost before it loses money. Margins are scenarios, not data."""
    row = pooled.query("history_weeks == @incrementality.PRE_WEEKS and group == 'All' "
                       "and window == 'actual' and outcome == 'change'").iloc[0]
    weeks = incrementality.POST_WEEKS
    return pd.DataFrame([{
        "assumed_margin": margin,
        "max_cost_per_contact_at_estimate": row["effect"] * weeks * margin,
        "max_cost_per_contact_at_upper_bound": row["ci_high"] * weeks * margin,
    } for margin in MARGIN_SCENARIOS])


def discount_correlation(con: duckdb.DuckDBPyConnection) -> dict[str, float]:
    """Do higher-value households rely more or less on discounts? (rank correlation)"""
    frame = con.execute("select net_sales, discount_rate from mart_household_segment "
                        "where discount_rate is not null").df().astype(float)
    rho, p_value = stats.spearmanr(frame["net_sales"], frame["discount_rate"])
    z, half = np.arctanh(rho), 1.96 / np.sqrt(len(frame) - 3)
    return {"spearman_rho": float(rho), "ci_low": float(np.tanh(z - half)),
            "ci_high": float(np.tanh(z + half)), "p_value": float(p_value), "households": len(frame)}


def export_bi(con: duckdb.DuckDBPyConnection, settings: Settings,
              extra: dict[str, pd.DataFrame]) -> None:
    shutil.rmtree(settings.bi_dir, ignore_errors=True)
    settings.bi_dir.mkdir(parents=True)
    for name, query in BI_QUERIES.items():
        con.execute(f"copy ({query}) to '{(settings.bi_dir / name).as_posix()}.parquet' (format parquet)")
    for name, frame in extra.items():
        frame.to_parquet(settings.bi_dir / f"{name}.parquet", index=False)


def analyze(settings: Settings) -> dict:
    tables_dir = settings.output_dir / "tables"
    shutil.rmtree(tables_dir, ignore_errors=True)
    tables_dir.mkdir(parents=True)
    with warehouse.connect(settings, read_only=True) as con:
        with step(log, "SQL analysis"):
            tables = run_sql_analysis(con, settings)
            tables["weekly_performance"] = con.execute(
                "select * from mart_weekly_performance order by week_no").df()
        with step(log, "campaign incrementality"):
            effects, pooled, balance, design = run_incrementality(con, settings)
        with step(log, "churn model"):
            churned = churn.fit(churn.snapshot(con, churn.TRAIN_CUTOFF_WEEK),
                                churn.snapshot(con, churn.TEST_CUTOFF_WEEK))
        with step(log, "price and promotion model"):
            products = con.execute("select * from mart_product_week order by product_id, week_no").df()
            price, price_department = pricing.fit(products), pricing.fit_by_department(products)
        with step(log, "forecast"):
            daily = con.execute("select date_day, cast(sum(net_sales) as double) as net_sales "
                                "from fact_sales group by 1 order by 1").df()
            series = daily.set_index(pd.DatetimeIndex(daily["date_day"]))["net_sales"]
            tested = forecast.backtest(series)
            scores = forecast.score(tested)
            future = forecast.forecast_next(series, tested, scores.loc[0, "model"])
        correlation = discount_correlation(con)
        totals = con.execute("""
            select count(*) as sales_lines, count(distinct basket_id) as trips,
                   count(distinct household_id) as households, count(distinct store_id) as stores,
                   cast(sum(net_sales) as double) as net_sales, cast(sum(shelf_value) as double) as shelf_value,
                   cast(sum(loyalty_discount) as double) as loyalty_discount,
                   cast(sum(coupon_match) as double) as coupon_match,
                   cast(sum(manufacturer_coupon) as double) as manufacturer_coupon,
                   (select count(*) from read_parquet($p)) as promotion_records
            from fact_sales""", {"p": f"{settings.landing_dir.as_posix()}/promotions.parquet"}).df()
        tables |= {
            "campaign_effects": effects, "campaign_effects_pooled": pooled,
            "campaign_balance": balance, "campaign_break_even": break_even(pooled),
            "holdout_test_design": design, "churn_odds_ratios": churned.odds,
            "churn_deciles": churned.deciles, "price_model": price,
            "price_model_by_department": price_department, "forecast_scores": scores,
            "forecast_next_28_days": future,
        }
        with step(log, "Power BI extracts"):
            export_bi(con, settings, {
                "campaign_effect": effects, "campaign_effect_pooled": pooled,
                "forecast_daily": future, "price_effect": price})
    for name, frame in tables.items():
        frame.to_csv(tables_dir / f"{name}.csv", index=False, float_format="%.6g",
                     date_format="%Y-%m-%d", lineterminator="\n")
    results = {"totals": _records(totals)[0], "churn": churned.metrics,
               "discount_correlation": correlation,
               **{name: _records(frame) for name, frame in tables.items()}}
    (settings.output_dir / "results.json").write_text(
        json.dumps(results, indent=1) + "\n", encoding="utf-8")
    return results
