"""How do price, display and mailer relate to units? Two-way fixed-effects regression."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

TERMS = {
    "log_shelf_price": "Shelf price elasticity",
    "log_discount": "Loyalty-discount elasticity",
    "display_share": "Display in all stores",
    "mailer_share": "Mailer in all stores",
}


def demean_two_way(values: np.ndarray, first: np.ndarray, second: np.ndarray,
                   max_iter: int = 500, tol: float = 1e-10) -> np.ndarray:
    """Remove both sets of group averages by alternating projections (panel may be unbalanced)."""
    out = values - values.mean(axis=0)
    for _ in range(max_iter):
        before = out.copy()
        for codes in (first, second):
            size = np.bincount(codes)
            for j in range(out.shape[1]):
                out[:, j] -= (np.bincount(codes, out[:, j]) / size)[codes]
        if np.abs(out - before).max() < tol:
            break
    return out


def fit(panel: pd.DataFrame) -> pd.DataFrame:
    """log(units) on price and promotion, within product and week; errors clustered by product."""
    data = panel[(panel["net_sales"] > 0) & (panel["units"] > 0)].copy()
    data["log_units"] = np.log(data["units"].astype(float))
    data["log_shelf_price"] = np.log(data["shelf_price"].astype(float))
    data["log_discount"] = np.log((data["net_price"] / data["shelf_price"]).astype(float))
    product = pd.factorize(data["product_id"])[0]
    week = pd.factorize(data["week_no"])[0]
    names = list(TERMS)
    within = demean_two_way(data[["log_units", *names]].to_numpy(float), product, week)
    y, x = within[:, 0], within[:, 1:]
    bread = np.linalg.inv(x.T @ x)
    beta = bread @ x.T @ y
    residual = y - x @ beta
    scores = np.zeros((product.max() + 1, x.shape[1]))
    np.add.at(scores, product, x * residual[:, None])
    groups = len(scores)
    covariance = bread @ (scores.T @ scores) @ bread * groups / (groups - 1)
    se = np.sqrt(np.diag(covariance))
    return pd.DataFrame({
        "term": names, "label": [TERMS[n] for n in names], "estimate": beta, "se": se,
        "ci_low": beta - 1.96 * se, "ci_high": beta + 1.96 * se,
        "p_value": 2 * stats.norm.sf(np.abs(beta / se)),
        "products": groups, "product_weeks": len(data),
        "r2_within": 1 - residual @ residual / (y @ y),
    })


def fit_by_department(panel: pd.DataFrame, minimum_products: int = 40) -> pd.DataFrame:
    parts = []
    for department, group in panel.groupby("department"):
        if group["product_id"].nunique() >= minimum_products:
            parts.append(fit(group).assign(department=department))
    if not parts:
        return pd.DataFrame(columns=["department", "term", "estimate", "se"])
    return pd.concat(parts, ignore_index=True)
