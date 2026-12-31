"""Write the browser dashboard and the summary documents from results.json."""

from __future__ import annotations

import json
from pathlib import Path
from string import Template

from promolens.config import PROJECT_ROOT, Settings

TEMPLATES = Path(__file__).parent / "templates"


def money(value: float, digits: int = 0) -> str:
    return f"{'-' if value < 0 else ''}${abs(value):,.{digits}f}"


def percent(value: float, digits: int = 1) -> str:
    return f"{value * 100:.{digits}f}%"


def find(rows: list[dict], **match: object) -> dict:
    return next(r for r in rows if all(r[k] == v for k, v in match.items()))


def facts(r: dict) -> dict[str, str]:
    """Every number quoted in the generated documents, formatted once."""
    t, churn, pooled = r["totals"], r["churn"], r["campaign_effects_pooled"]
    main = find(pooled, history_weeks=12, group="All", window="actual", outcome="change")
    placebo = find(pooled, history_weeks=12, group="All", window="placebo", outcome="change")
    short = find(pooled, history_weeks=5, group="All", window="actual", outcome="change")
    short_placebo = find(pooled, history_weeks=5, group="All", window="placebo", outcome="change")
    price = {row["term"]: row for row in r["price_model"]}
    naive = r["q06_naive_campaign_view"]
    contacted = find(naive, household_group="Contacted at least once")
    others = find(naive, household_group="Never contacted")
    core = find(r["q02_segment_value"], segment="Core")
    even = find(r["campaign_break_even"], assumed_margin=0.25)
    design = find(r["holdout_test_design"], lift=0.05)
    smaller = find(r["holdout_test_design"], lift=0.03)
    forecast, bench = r["forecast_scores"][0], next(
        s for s in r["forecast_scores"] if "benchmark" in s["model"])
    bridge = {row["driver"]: row for row in r["q01_revenue_bridge"]}
    first, last = bridge["Sales per trip"]["sales_first"], bridge["Sales per trip"]["sales_last"]
    elasticity = price["log_discount"]["estimate"]
    top_two = r["churn_deciles"][0]["share_of_lapsers"] + r["churn_deciles"][1]["share_of_lapsers"]
    grocery = find(r["q05_discount_funding"], department="GROCERY")
    decline = r["q03_declining_categories"]
    return {
        "households": f"{t['households']:,}", "trips": f"{t['trips']:,}",
        "sales_lines": f"{t['sales_lines']:,}", "promotion_records": f"{t['promotion_records']:,}",
        "stores": f"{t['stores']:,}", "net_sales": money(t["net_sales"] / 1e6, 2) + "M",
        "loyalty_discount": money(t["loyalty_discount"]), "coupon_match": money(t["coupon_match"]),
        "manufacturer_coupon": money(t["manufacturer_coupon"]),
        "discount_rate": percent((t["loyalty_discount"] + t["coupon_match"]) / t["shelf_value"]),
        "contacted_sales": money(contacted["sales_per_household"]),
        "other_sales": money(others["sales_per_household"]),
        "naive_ratio": f"{contacted['sales_per_household'] / others['sales_per_household']:.1f}",
        "raw_gap": money(main["raw_gap"], 2), "effect": money(main["effect"], 2),
        "effect_low": money(main["ci_low"], 2), "effect_high": money(main["ci_high"], 2),
        "effect_pct": percent(main["effect"] / main["baseline_weekly_spend"]),
        "baseline": money(main["baseline_weekly_spend"], 2),
        "campaigns_pooled": str(main["campaigns"]), "contacts_pooled": f"{main['contacts']:,}",
        "gap_explained": percent(main["effect"] / main["raw_gap"], 0),
        "placebo": money(placebo["effect"], 2), "placebo_low": money(placebo["ci_low"], 2),
        "placebo_high": money(placebo["ci_high"], 2),
        "short_effect": money(short["effect"], 2), "short_p": f"{short['p_value']:.3f}",
        "short_placebo": money(short_placebo["effect"], 2),
        "short_placebo_p": f"{short_placebo['p_value']:.3f}",
        "min_adjusted_p": f"{min(e['p_adjusted'] for e in r['campaign_effects']):.2f}",
        "campaigns_tested": str(len(r["campaign_effects"])),
        "even_estimate": money(even["max_cost_per_contact_at_estimate"], 2),
        "even_upper": money(even["max_cost_per_contact_at_upper_bound"], 2),
        "test_households": f"{design['households_cuped']:,}",
        "test_households_raw": f"{design['households_unadjusted']:,}",
        "test_households_3pct": f"{smaller['households_cuped']:,}",
        "test_dollars": money(design["dollars_per_week"], 2),
        "core_households": percent(core["household_share"], 0), "core_sales": percent(core["sales_share"], 0),
        "top_decile_sales": percent(r["q10_value_concentration"][0]["sales_share"], 0),
        "auc": f"{churn['auc']:.2f}", "auc_recency": f"{churn['auc_recency_only']:.2f}",
        "lapse_rate": percent(churn["test_lapse_rate"]), "top_two_capture": percent(top_two, 0),
        "top_capture": percent(churn["top_decile_capture"], 0),
        "active_households": f"{churn['test_households']:,}",
        "elasticity": f"{elasticity:.2f}", "elasticity_low": f"{price['log_discount']['ci_low']:.2f}",
        "elasticity_high": f"{price['log_discount']['ci_high']:.2f}",
        "break_even_margin": percent(1 / abs(elasticity), 0),
        "display_lift": percent(2.718281828 ** (price["display_share"]["estimate"] * 0.1) - 1, 0),
        "mailer_lift": percent(2.718281828 ** (price["mailer_share"]["estimate"] * 0.1) - 1, 0),
        "products_modelled": f"{price['log_discount']['products']:,}",
        "sales_growth": percent(last / first - 1), "sales_growth_dollars": money(last - first),
        "basket_growth": percent(bridge["Sales per trip"]["pct_change"]),
        "basket_effect": money(bridge["Sales per trip"]["sales_effect"]),
        "grocery_discount_share": percent(grocery["share_of_loyalty_discount"], 0),
        "decline_1": decline[0]["product_category"].lower(), "decline_1_change": money(decline[0]["sales_change"]),
        "decline_1_pct": percent(decline[0]["pct_change"]),
        "decline_2": decline[1]["product_category"].lower(), "decline_2_change": money(decline[1]["sales_change"]),
        "decline_2_pct": percent(decline[1]["pct_change"]),
        "forecast_error": percent(forecast["daily_wape"]), "benchmark_error": percent(bench["daily_wape"]),
        "forecast_4wk": percent(forecast["four_week_wape"]), "benchmark_4wk": percent(bench["four_week_wape"]),
        "backtests": str(forecast["origins"]),
        "discount_rho": f"{r['discount_correlation']['spearman_rho']:.2f}",
    }


def render(settings: Settings, docs_dir: Path | None = None, dashboard: Path | None = None) -> None:
    results = json.loads((settings.output_dir / "results.json").read_text(encoding="utf-8"))
    dashboard = dashboard or PROJECT_ROOT / "dashboard" / "index.html"
    docs_dir = docs_dir or PROJECT_ROOT / "docs"
    dashboard.parent.mkdir(parents=True, exist_ok=True)
    docs_dir.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(results, separators=(",", ":")).replace("<", "\\u003c")
    page = (TEMPLATES / "dashboard.html").read_text(encoding="utf-8")
    dashboard.write_text(page.replace("__DATA__", payload), encoding="utf-8", newline="\n")
    values = facts(results)
    for template in sorted(TEMPLATES.glob("*.md")):
        body = Template(template.read_text(encoding="utf-8")).substitute(values)
        (docs_dir / template.name).write_text(body, encoding="utf-8", newline="\n")
