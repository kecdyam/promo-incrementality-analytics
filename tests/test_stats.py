import numpy as np
import pandas as pd
import pytest

from promolens.stats import churn, experiment, forecast, incrementality, pricing


def targeted_campaign(effect: float, seed: int = 3, n: int = 6000) -> pd.DataFrame:
    """Bigger spenders are more likely to be contacted; `effect` is the true lift."""
    rng = np.random.default_rng(seed)
    level = rng.gamma(2, 25, n)
    treated = rng.random(n) < 1 / (1 + np.exp(3 - level / 25))
    frame = pd.DataFrame({f"spend_block{i}": level + rng.normal(0, 15, n) for i in range(1, 5)})
    frame["trips"] = level / 10 + rng.normal(0, 1, n)
    for name in ("active_weeks", "discount_rate", "used_coupon", "promoted_share",
                 "prior_contacts", "has_demographics"):
        frame[name] = rng.random(n)
    frame["pre_spend"] = frame.filter(like="spend_block").mean(axis=1)
    frame["treated"] = treated
    # Spending drifts with level, so an unadjusted before-after comparison is wrong too.
    frame["post_spend"] = 0.8 * level + 10 + rng.normal(0, 15, n) + effect * treated
    frame["change"] = frame["post_spend"] - frame["pre_spend"]
    return frame


@pytest.mark.parametrize("truth", [0.0, 5.0])
def test_recovers_the_true_effect_where_the_raw_gap_does_not(truth):
    frame = targeted_campaign(truth)
    raw = frame.groupby("treated")["post_spend"].mean().diff().iloc[-1]
    result = incrementality.estimate(frame)
    assert raw > truth + 20
    assert result.ci[0] <= truth <= result.ci[1]
    assert abs(result.att - truth) < 2


def test_balancing_matches_every_average():
    frame = targeted_campaign(0)
    before = incrementality.standardised_gaps(frame)
    after = incrementality.standardised_gaps(frame, incrementality.balance_weights(frame))
    assert before.abs().max() > 0.5
    assert after.abs().max() < 0.001


def test_impossible_balance_raises():
    with pytest.raises(incrementality.BalanceError):
        incrementality.entropy_balance(np.random.default_rng(1).random((50, 2)), np.array([5.0, 5.0]))


def test_bootstrap_agrees_with_the_analytic_error():
    frame = targeted_campaign(5, n=2500)
    point, se, _ = incrementality.pooled_bootstrap([frame], 150, 1)
    analytic = incrementality.estimate(frame)
    assert point == pytest.approx(analytic.att, abs=0.05)
    assert se == pytest.approx(analytic.se, rel=0.35)


def test_benjamini_hochberg_known_values():
    adjusted = incrementality.benjamini_hochberg(pd.Series([0.01, 0.04, 0.03, 0.5]))
    assert adjusted.round(4).tolist() == [0.04, 0.0533, 0.0533, 0.5]


def test_panel_frame_uses_only_earlier_weeks_for_covariates(con):
    tables = [con.execute(f"select * from {t}").df() for t in (
        "mart_campaign_panel", "fact_campaign_contact", "dim_campaign", "dim_household")]
    base = incrementality.household_frame(*tables, campaign_id=1)
    tables[0].loc[tables[0]["relative_week"] >= 0, "net_sales"] += 1000
    changed = incrementality.household_frame(*tables, campaign_id=1)
    names = incrementality.covariates_of(base)
    pd.testing.assert_frame_equal(base[names], changed[names])
    assert (changed["post_spend"] > base["post_spend"]).any()


def test_price_model_recovers_known_elasticities():
    rng = np.random.default_rng(5)
    product, week = np.repeat(np.arange(120), 50), np.tile(np.arange(50), 120)
    shelf = np.exp(rng.normal(1, 0.1, 6000))
    cut = np.exp(-rng.random(6000) * 0.4)
    display, mailer = rng.random(6000), rng.random(6000)
    log_units = (rng.normal(3, 1, 120)[product] + rng.normal(0, 0.2, 50)[week] - 0.8 * np.log(shelf)
                 - 1.7 * np.log(cut) + 0.9 * display + 0.3 * mailer + rng.normal(0, 0.2, 6000))
    units = np.exp(log_units)
    fitted = pricing.fit(pd.DataFrame({
        "product_id": product, "week_no": week, "units": units, "net_sales": units * shelf * cut,
        "shelf_price": shelf, "net_price": shelf * cut, "display_share": display, "mailer_share": mailer}))
    assert fitted["estimate"].to_numpy() == pytest.approx([-0.8, -1.7, 0.9, 0.3], abs=0.06)


def test_churn_features_ignore_the_future(con):
    frame = churn.snapshot(con, 26)
    assert frame["recency_days"].between(0, 56).all()
    assert set(frame["lapsed"].unique()) <= {0, 1}


def test_backtest_never_trains_on_the_period_it_predicts():
    days = pd.date_range("2017-01-01", periods=364)
    sales = pd.Series(10_000 + 2_000 * (days.dayofweek >= 5) + np.arange(364.0), index=days)
    results = forecast.backtest(sales)
    assert (results["date_day"] > results["origin"]).all()
    assert forecast.score(results)["daily_wape"].max() < 0.05
    ahead = forecast.forecast_next(sales, results, "Calendar regression")
    assert len(ahead) == 28 and (ahead["low_80"] <= ahead["high_80"]).all()


def test_sample_size_and_detectable_effect_are_inverses():
    n = experiment.required_households(effect=2.5, sd=30)
    assert experiment.detectable_effect(n, sd=30) == pytest.approx(2.5, rel=0.001)
    assert n == 4521  # hand check: 4 x ((1.95996 + 0.84162) x 30 / 2.5)^2
