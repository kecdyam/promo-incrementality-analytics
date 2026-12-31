"""Did campaigns create extra sales? Entropy-balanced difference-in-differences.

Contacted households were chosen because they already shopped more, so a raw comparison
credits the campaign with spending that would have happened anyway. For each campaign:

1. measure every household in the 5 weeks before the start and the 6 weeks after it;
2. weight households that were not contacted until their pre-period averages match those
   of contacted households exactly (entropy balancing, Hainmueller 2012);
3. compare the change in weekly spend between the two groups.

The placebo test repeats this with a pretend start 6 weeks early, when the true effect is 0.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

log = logging.getLogger(__name__)

PRE_WEEKS = 12
POST_WEEKS = 6
PLACEBO_OFFSET = -POST_WEEKS
# Spend history enters as consecutive blocks, so both level and trend are matched.
HISTORY_BLOCKS = {12: ((-12, -9), (-8, -5), (-4, -3), (-2, -1)), 5: ((-5, -4), (-3, -2), (-1, -1))}
BEHAVIOUR = [
    "trips", "active_weeks", "discount_rate", "used_coupon",
    "promoted_share", "prior_contacts", "has_demographics",
]


class BalanceError(RuntimeError):
    """No set of positive weights makes the comparison group match."""


@dataclass(frozen=True)
class Effect:
    treated: int
    controls: int
    effective_controls: float
    baseline: float
    att: float
    se: float

    @property
    def ci(self) -> tuple[float, float]:
        return self.att - 1.96 * self.se, self.att + 1.96 * self.se

    @property
    def p_value(self) -> float:
        return float(2 * stats.norm.sf(abs(self.att / self.se)))


def entropy_balance(
    controls: np.ndarray, target: np.ndarray, base: np.ndarray | None = None,
    max_iter: int = 200, tol: float = 1e-6,
) -> np.ndarray:
    """Weights (summing to 1) that move the control means onto the target means.

    Newton's method on the convex dual, with step halving.
    """
    scale = controls.std(axis=0)
    keep = scale > 1e-9
    x = (controls[:, keep] - target[keep]) / scale[keep]
    base = np.full(len(x), 1 / len(x)) if base is None else base / base.sum()
    lam = np.zeros(x.shape[1])

    def solve(lam: np.ndarray) -> tuple[float, np.ndarray]:
        score = x @ lam
        shift = score.max()
        raw = base * np.exp(score - shift)
        return float(np.log(raw.sum()) + shift), raw / raw.sum()

    loss, weights = solve(lam)
    for _ in range(max_iter):
        gradient = weights @ x
        if np.abs(gradient).max() < tol:
            return weights
        hessian = (x * weights[:, None]).T @ x - np.outer(gradient, gradient)
        step = np.linalg.solve(hessian + 1e-9 * np.eye(len(lam)), gradient)
        size = 1.0
        while size > 1e-8:
            new_loss, new_weights = solve(lam - size * step)
            if new_loss <= loss - 1e-4 * size * float(gradient @ step):
                break
            size /= 2
        else:
            break
        lam, loss, weights = lam - size * step, new_loss, new_weights
    if np.abs(weights @ x).max() < 1e-3:
        return weights
    raise BalanceError("comparison group cannot be balanced")


def household_frame(
    panel: pd.DataFrame, contacts: pd.DataFrame, campaigns: pd.DataFrame,
    households: pd.DataFrame, campaign_id: int, offset: int = 0, pre_weeks: int = PRE_WEEKS,
) -> pd.DataFrame:
    """One row per household: pre-period covariates, outcome change, contacted flag.

    `offset` moves the pretend start date by whole weeks (negative = earlier) for placebos.
    """
    one = panel[panel["campaign_id"] == campaign_id].copy()
    one["w"] = one["relative_week"] - offset
    pre = one[one["w"].between(-pre_weeks, -1)]
    post = one[one["w"].between(0, POST_WEEKS - 1)]
    start = campaigns.set_index("campaign_id").loc[campaign_id, "start_date"]
    start = pd.Timestamp(start) + pd.Timedelta(weeks=offset)
    earlier = campaigns.loc[pd.to_datetime(campaigns["start_date"]) < start, "campaign_id"]

    frame = households.set_index("household_id")[["has_demographics"]].astype(float)
    for number, (first, last) in enumerate(HISTORY_BLOCKS[pre_weeks], start=1):
        block = pre[pre["w"].between(first, last)].groupby("household_id")["net_sales"].sum()
        frame[f"spend_block{number}"] = block / (last - first + 1)
    sums = pre.groupby("household_id")[
        ["net_sales", "trips", "promoted_sales", "loyalty_discount", "manufacturer_coupon"]].sum()
    frame["trips"] = sums["trips"]
    frame["active_weeks"] = pre.groupby("household_id")["w"].nunique()
    shelf = sums["net_sales"] + sums["loyalty_discount"]
    frame["discount_rate"] = sums["loyalty_discount"] / shelf.where(shelf > 0)
    frame["promoted_share"] = sums["promoted_sales"] / sums["net_sales"].where(sums["net_sales"] > 0)
    frame["used_coupon"] = (sums["manufacturer_coupon"] > 0).astype(float)
    frame["prior_contacts"] = (
        contacts[contacts["campaign_id"].isin(earlier)].groupby("household_id").size())
    outcome = post.groupby("household_id")[["net_sales", "trips", "promoted_sales"]].sum()
    frame["pre_spend"] = sums["net_sales"] / pre_weeks
    frame["post_spend"] = outcome["net_sales"] / POST_WEEKS
    frame["post_trips"] = outcome["trips"] / POST_WEEKS
    frame["pre_promoted"] = sums["promoted_sales"] / pre_weeks
    frame["post_promoted"] = outcome["promoted_sales"] / POST_WEEKS
    frame = frame.fillna(0.0)
    chosen = contacts.loc[contacts["campaign_id"] == campaign_id, "household_id"]
    frame["treated"] = frame.index.isin(chosen)
    frame["change"] = frame["post_spend"] - frame["pre_spend"]
    frame["trips_change"] = frame["post_trips"] - frame["trips"] / pre_weeks
    frame["promoted_change"] = frame["post_promoted"] - frame["pre_promoted"]
    return frame[frame["active_weeks"] > 0]  # only households shopping before the campaign


def covariates_of(frame: pd.DataFrame) -> list[str]:
    return [c for c in frame.columns if c.startswith("spend_block")] + BEHAVIOUR


def balance_weights(frame: pd.DataFrame, covariates: list[str] | None = None,
                    counts: np.ndarray | None = None) -> np.ndarray:
    """Row weights: contacted households sum to 1, comparison households sum to 1."""
    counts = np.ones(len(frame)) if counts is None else counts
    covariates = covariates or covariates_of(frame)
    treated = frame["treated"].to_numpy() & (counts > 0)
    control = ~frame["treated"].to_numpy() & (counts > 0)
    x = frame[covariates].to_numpy(float)
    target = np.average(x[treated], axis=0, weights=counts[treated])
    weights = np.zeros(len(frame))
    weights[treated] = counts[treated] / counts[treated].sum()
    weights[control] = entropy_balance(x[control], target, counts[control])
    return weights


def estimate(frame: pd.DataFrame, outcome: str = "change",
             covariates: list[str] | None = None) -> Effect:
    """Effect on contacted households, in dollars per household per week."""
    covariates = covariates or covariates_of(frame)
    weights = balance_weights(frame, covariates)
    treated = frame["treated"].to_numpy()
    y = frame[outcome].to_numpy(float)
    x = np.column_stack([np.ones(len(frame)), frame[covariates].to_numpy(float)])
    # The outcome regression leaves the balanced estimate unchanged and sharpens its error.
    root = np.sqrt(weights[~treated])
    beta = np.linalg.lstsq(x[~treated] * root[:, None], y[~treated] * root, rcond=None)[0]
    residual = y - x @ beta
    att = float(weights[treated] @ residual[treated] - weights[~treated] @ residual[~treated])
    variance = (weights[treated] ** 2 @ (residual[treated] - att) ** 2
                + weights[~treated] ** 2 @ residual[~treated] ** 2)
    return Effect(
        treated=int(treated.sum()), controls=int((~treated).sum()),
        effective_controls=float(1 / np.sum(weights[~treated] ** 2)),
        baseline=float(frame.loc[treated, "pre_spend"].mean()),
        att=att, se=float(np.sqrt(variance)),
    )


def match_estimate(frame: pd.DataFrame, covariates: list[str] | None = None) -> tuple[float, float]:
    """Check with a different method: nearest neighbour on standardised covariates."""
    from scipy.spatial import cKDTree

    x = frame[covariates or covariates_of(frame)].to_numpy(float)
    x = (x - x.mean(axis=0)) / np.where(x.std(axis=0) > 0, x.std(axis=0), 1)
    treated = frame["treated"].to_numpy()
    y = frame["change"].to_numpy(float)
    _, index = cKDTree(x[~treated]).query(x[treated], k=1)
    gaps = y[treated] - y[~treated][index]
    reuse = np.bincount(index, minlength=(~treated).sum())
    n = len(gaps)
    variance = gaps.var(ddof=1) / n + float((reuse * (reuse - 1)).sum()) * y[~treated].var() / n**2
    return float(gaps.mean()), float(np.sqrt(variance))


def standardised_gaps(frame: pd.DataFrame, weights: np.ndarray | None = None,
                      covariates: list[str] | None = None) -> pd.Series:
    covariates = covariates or covariates_of(frame)
    treated = frame["treated"].to_numpy()
    x = frame[covariates].to_numpy(float)
    spread = np.sqrt((x[treated].var(axis=0) + x[~treated].var(axis=0)) / 2)
    control_weights = None if weights is None else weights[~treated]
    gap = x[treated].mean(axis=0) - np.average(x[~treated], axis=0, weights=control_weights)
    return pd.Series(np.divide(gap, spread, out=np.zeros_like(gap), where=spread > 0), covariates)


def pooled_bootstrap(frames: list[pd.DataFrame], reps: int, seed: int,
                     outcome: str = "change") -> tuple[float, float, np.ndarray]:
    """Average effect per contact across campaigns, resampling whole households.

    The same households appear in several campaigns, so campaigns are not independent.
    Balancing is repeated inside every resample.
    """
    rng = np.random.default_rng(seed)
    ids = np.array(sorted(set().union(*(frame.index for frame in frames))))
    position = {household: i for i, household in enumerate(ids)}
    lookups = [np.array([position[h] for h in frame.index]) for frame in frames]

    def pooled(counts: np.ndarray) -> float:
        total = size = 0.0
        for frame, lookup in zip(frames, lookups, strict=True):
            own = counts[lookup]
            weights = balance_weights(frame, counts=own)
            treated = frame["treated"].to_numpy()
            y = frame[outcome].to_numpy(float)
            n = own[treated].sum()
            total += n * (weights[treated] @ y[treated] - weights[~treated] @ y[~treated])
            size += n
        return total / size

    point = pooled(np.ones(len(ids)))
    draws = []
    for _ in range(reps):
        counts = np.bincount(rng.integers(0, len(ids), len(ids)), minlength=len(ids)).astype(float)
        try:
            draws.append(pooled(counts))
        except BalanceError:
            continue
    draws_array = np.array(draws)
    log.info("pooled %s: %d of %d resamples balanced", outcome, len(draws_array), reps)
    if len(draws_array) < 0.9 * reps:
        raise BalanceError(f"only {len(draws_array)} of {reps} resamples could be balanced")
    return point, float(draws_array.std(ddof=1)), draws_array


def benjamini_hochberg(p_values: pd.Series) -> pd.Series:
    """False-discovery-rate adjusted p-values."""
    order = p_values.sort_values(ascending=False)
    ranks = np.arange(len(order), 0, -1)
    adjusted = np.minimum.accumulate(order.to_numpy() * len(order) / ranks).clip(max=1)
    return pd.Series(adjusted, order.index).reindex(p_values.index)
