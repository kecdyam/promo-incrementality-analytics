"""Which active households are about to stop shopping? Logistic regression, tested on later weeks."""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

HISTORY_WEEKS = 26
RECENT_WEEKS = 8
OUTCOME_WEEKS = 8
TRAIN_CUTOFF_WEEK = 26
TEST_CUTOFF_WEEK = 44

FEATURES = {
    "log_recency_days": "Days since last trip (log)",
    "log_trips": "Trips in 26 weeks (log)",
    "log_basket": "Sales per trip (log)",
    "trend": "Recent vs earlier weekly spend",
    "active_week_share": "Share of weeks with a trip",
    "departments": "Departments shopped",
    "discount_rate": "Loyalty discount rate",
    "private_label_share": "Private-label share",
    "was_contacted": "Contacted by a campaign",
}

SQL = """
with history as (
    select f.*, p.brand, p.department
    from fact_sales f join dim_product p using (product_id)
    where week_no > $cutoff - $history and week_no <= $cutoff
),
cutoff_day as (select max(date_day) as d from dim_date where week_no = $cutoff),
features as (
    select
        household_id,
        date_diff('day', max(date_day), any_value(d))                        as recency_days,
        count(distinct basket_id)                                            as trips,
        cast(sum(net_sales) as double)                                       as net_sales,
        cast(coalesce(sum(net_sales) filter (where week_no > $cutoff - $recent), 0) as double) as recent_sales,
        count(distinct week_no) / $history                                   as active_week_share,
        count(distinct department)                                           as departments,
        cast(sum(loyalty_discount) / nullif(sum(shelf_value), 0) as double)  as discount_rate,
        cast(sum(net_sales) filter (where brand = 'Private') / nullif(sum(net_sales), 0) as double)
                                                                             as private_label_share
    from history cross join cutoff_day
    group by household_id
    having max(week_no) > $cutoff - $recent
)
select f.*,
    exists (select 1 from fact_campaign_contact k join dim_campaign c using (campaign_id), cutoff_day
            where k.household_id = f.household_id and c.start_date <= d) as was_contacted,
    not exists (select 1 from fact_sales s where s.household_id = f.household_id
                and s.week_no > $cutoff and s.week_no <= $cutoff + $outcome) as lapsed
from features f
order by household_id
"""


@dataclass(frozen=True)
class ChurnResult:
    metrics: dict[str, float]
    odds: pd.DataFrame
    deciles: pd.DataFrame


def snapshot(con: duckdb.DuckDBPyConnection, cutoff: int) -> pd.DataFrame:
    """Features use only weeks up to the cutoff; the outcome uses only weeks after it."""
    frame = con.execute(SQL, {"cutoff": cutoff, "history": HISTORY_WEEKS,
                              "recent": RECENT_WEEKS, "outcome": OUTCOME_WEEKS}).df()
    earlier = (frame["net_sales"] - frame["recent_sales"]) / (HISTORY_WEEKS - RECENT_WEEKS)
    recent = frame["recent_sales"] / RECENT_WEEKS
    frame["trend"] = (recent - earlier) / (recent + earlier).where(recent + earlier > 0)
    frame["log_recency_days"] = np.log1p(frame["recency_days"])
    frame["log_trips"] = np.log(frame["trips"])
    frame["log_basket"] = np.log1p(frame["net_sales"] / frame["trips"])
    frame = frame.fillna({"trend": 0, "discount_rate": 0, "private_label_share": 0})
    return frame.astype({"was_contacted": float, "lapsed": int})


def fit(train: pd.DataFrame, test: pd.DataFrame) -> ChurnResult:
    names = list(FEATURES)
    mean, spread = train[names].mean(), train[names].std().replace(0, 1)

    def design(frame: pd.DataFrame) -> pd.DataFrame:
        return sm.add_constant((frame[names] - mean) / spread, has_constant="add")

    model = sm.Logit(train["lapsed"], design(train)).fit(disp=0, cov_type="HC1")
    score = np.asarray(model.predict(design(test)))
    actual = test["lapsed"].to_numpy()
    interval = model.conf_int()
    odds = pd.DataFrame({
        "feature": names,
        "label": [FEATURES[n] for n in names],
        "odds_ratio": np.exp(model.params[names].to_numpy()),
        "ci_low": np.exp(interval.loc[names, 0].to_numpy()),
        "ci_high": np.exp(interval.loc[names, 1].to_numpy()),
        "p_value": model.pvalues[names].to_numpy(),
    }).sort_values("odds_ratio", ascending=False, ignore_index=True)

    ranked = pd.DataFrame({"score": score, "lapsed": actual}).sort_values(
        "score", ascending=False, ignore_index=True)
    ranked["risk_decile"] = (np.arange(len(ranked)) * 10 // len(ranked)) + 1
    deciles = ranked.groupby("risk_decile").agg(
        households=("lapsed", "size"), lapsed=("lapsed", "sum"),
        average_score=("score", "mean")).reset_index()
    deciles["lapse_rate"] = deciles["lapsed"] / deciles["households"]
    deciles["share_of_lapsers"] = deciles["lapsed"] / deciles["lapsed"].sum()
    metrics = {
        "train_households": len(train), "test_households": len(test),
        "train_lapse_rate": float(train["lapsed"].mean()),
        "test_lapse_rate": float(actual.mean()),
        "auc": float(roc_auc_score(actual, score)),
        "auc_recency_only": float(roc_auc_score(actual, test["recency_days"])),
        "average_precision": float(average_precision_score(actual, score)),
        "brier": float(brier_score_loss(actual, score)),
        "brier_base_rate": float(brier_score_loss(actual, np.full(len(actual), train["lapsed"].mean()))),
        "top_decile_capture": float(deciles.loc[0, "share_of_lapsers"]),
        "top_decile_lapse_rate": float(deciles.loc[0, "lapse_rate"]),
    }
    return ChurnResult(metrics, odds, deciles)
