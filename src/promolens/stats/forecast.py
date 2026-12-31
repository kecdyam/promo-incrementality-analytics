"""Four-week sales forecast, chosen by rolling-origin backtest against a simple benchmark."""

from __future__ import annotations

import warnings
from collections.abc import Callable

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

HORIZON = 28
FIRST_ORIGIN = 168
ORIGIN_STEP = 14
MAJOR_HOLIDAYS = {
    "2016-12-25", "2017-01-01", "2017-05-29", "2017-07-04", "2017-09-04",
    "2017-11-23", "2017-12-25", "2018-01-01",
}


def calendar_features(days: pd.DatetimeIndex) -> pd.DataFrame:
    holidays = pd.DatetimeIndex(sorted(MAJOR_HOLIDAYS))
    frame = pd.DataFrame(index=days)
    frame["constant"] = 1.0
    for weekday in range(1, 7):
        frame[f"weekday_{weekday}"] = (days.dayofweek == weekday).astype(float)
    frame["first_week_of_month"] = (days.day <= 7).astype(float)
    frame["holiday"] = days.isin(holidays).astype(float)
    frame["three_days_before_holiday"] = np.any(
        [days.isin(holidays - pd.Timedelta(days=d)) for d in (1, 2, 3)], axis=0).astype(float)
    return frame


def recent_weekday_mean(history: pd.Series, future: pd.DatetimeIndex) -> np.ndarray:
    """Benchmark: average of the last four matching weekdays."""
    recent = history.iloc[-28:]
    means = recent.groupby(recent.index.dayofweek).mean()
    return means.reindex(future.dayofweek).to_numpy()


def exponential_smoothing(history: pd.Series, future: pd.DatetimeIndex) -> np.ndarray:
    # Christmas Day is missing (stores closed); fill it so the weekly pattern stays aligned.
    series = history.asfreq("D").interpolate()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model = ExponentialSmoothing(series, seasonal="add", seasonal_periods=7,
                                     initialization_method="estimated").fit()
    return model.forecast((future[-1] - series.index[-1]).days).reindex(future).to_numpy()


def calendar_regression(history: pd.Series, future: pd.DatetimeIndex) -> np.ndarray:
    """Weekday, start-of-month and holiday effects on log sales, with a light ridge penalty."""
    x = calendar_features(history.index).to_numpy()
    y = np.log(history.to_numpy())
    penalty = np.eye(x.shape[1])
    penalty[0, 0] = 0
    beta = np.linalg.solve(x.T @ x + penalty, x.T @ y)
    smear = np.exp(y - x @ beta).mean()
    return np.exp(calendar_features(future).to_numpy() @ beta) * smear


MODELS: dict[str, Callable[[pd.Series, pd.DatetimeIndex], np.ndarray]] = {
    "Recent weekday mean (benchmark)": recent_weekday_mean,
    "Exponential smoothing": exponential_smoothing,
    "Calendar regression": calendar_regression,
}


def backtest(sales: pd.Series) -> pd.DataFrame:
    """One row per model, origin and day. Each forecast sees only days before its origin."""
    rows = []
    for origin in range(FIRST_ORIGIN, len(sales) - HORIZON + 1, ORIGIN_STEP):
        history, actual = sales.iloc[:origin], sales.iloc[origin:origin + HORIZON]
        for name, model in MODELS.items():
            rows.append(pd.DataFrame({
                "model": name, "origin": history.index[-1], "date_day": actual.index,
                "actual": actual.to_numpy(), "forecast": model(history, actual.index)}))
    return pd.concat(rows, ignore_index=True)


def score(results: pd.DataFrame) -> pd.DataFrame:
    grouped = results.assign(error=(results["actual"] - results["forecast"]).abs()).groupby("model")
    daily = grouped["error"].sum() / grouped["actual"].sum()
    totals = results.groupby(["model", "origin"])[["actual", "forecast"]].sum()
    totals["miss"] = (totals["actual"] - totals["forecast"]).abs()
    four_week = totals.groupby("model")["miss"].sum() / totals.groupby("model")["actual"].sum()
    bias = grouped["forecast"].sum() / grouped["actual"].sum() - 1
    out = pd.DataFrame({"daily_wape": daily, "four_week_wape": four_week, "bias": bias,
                        "origins": grouped["origin"].nunique()})
    return out.reset_index().sort_values("daily_wape", ignore_index=True)


def forecast_next(sales: pd.Series, results: pd.DataFrame, model: str) -> pd.DataFrame:
    """Next 28 days with an 80% range taken from the backtest's own percentage errors."""
    future = pd.date_range(sales.index[-1] + pd.Timedelta(days=1), periods=HORIZON)
    point = MODELS[model](sales, future)
    own = results[results["model"] == model]
    ratio = own["actual"] / own["forecast"]
    return pd.DataFrame({"date_day": future, "forecast": point,
                         "low_80": point * ratio.quantile(0.1), "high_80": point * ratio.quantile(0.9)})
