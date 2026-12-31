"""Design of the randomised holdout test that would settle the campaign question."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def required_households(effect: float, sd: float, holdout_share: float = 0.5,
                        power: float = 0.8, alpha: float = 0.05) -> int:
    """Total households for a two-sided test on mean weekly spend."""
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return int(np.ceil((z * sd / effect) ** 2 / (holdout_share * (1 - holdout_share))))


def detectable_effect(households: int, sd: float, holdout_share: float = 0.5,
                      power: float = 0.8, alpha: float = 0.05) -> float:
    z = stats.norm.ppf(1 - alpha / 2) + stats.norm.ppf(power)
    return float(z * sd / np.sqrt(households * holdout_share * (1 - holdout_share)))


def design_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Sample sizes from the real spend variance, with and without pre-period adjustment (CUPED)."""
    treated = frame[frame["treated"]]
    raw = float(treated["post_spend"].std())
    correlation = float(treated["post_spend"].corr(treated["pre_spend"]))
    adjusted = raw * np.sqrt(1 - correlation**2)
    baseline = float(treated["pre_spend"].mean())
    rows = []
    for lift in (0.02, 0.03, 0.05, 0.10):
        effect = baseline * lift
        rows.append({
            "lift": lift, "dollars_per_week": effect,
            "households_unadjusted": required_households(effect, raw),
            "households_cuped": required_households(effect, adjusted),
            "households_cuped_20pct_holdout": required_households(effect, adjusted, 0.2),
        })
    return pd.DataFrame(rows).assign(
        baseline=baseline, sd_raw=raw, sd_cuped=adjusted, correlation=correlation)
