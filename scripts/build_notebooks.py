"""Write the analysis notebooks. Execute them with: make notebooks"""

from __future__ import annotations

import nbformat as nbf

from promolens.config import PROJECT_ROOT

SETUP = """import pandas as pd
import matplotlib.pyplot as plt
from promolens import warehouse
from promolens.config import load_settings

settings = load_settings()
con = warehouse.connect(settings, read_only=True)
BLUE, ORANGE = "#257de0", "#f47230"
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "figure.figsize": (8, 3.6)})
sql = lambda q: con.execute(q).df()"""

NOTEBOOKS = {
    "01_exploration": [
        ("md", "# 1. Exploration\nWhat is in the data, what is wrong with it, and what do sales look like?"),
        ("code", SETUP),
        ("md", "## Size and source checks"),
        ("code", "pd.read_csv(settings.output_dir / 'source_checks.csv')"),
        ("md", "Warnings are kept and explained, not hidden. Zero-quantity lines carry sales value, so they "
               "count in sales but not in unit prices."),
        ("md", "## The time-zone trap\nTimestamps are stored in UTC. Without conversion, late shopping moves "
               "to the next day. Trading hours show the converted times are sensible."),
        ("code", "hours = sql('select sale_hour, count(distinct basket_id) trips from fact_sales group by 1 order by 1')\n"
                 "ax = hours.plot.bar(x='sale_hour', y='trips', color=BLUE, legend=False, width=.8)\n"
                 "ax.set(title='Trips by store-local hour', xlabel='Hour', ylabel='Trips'); plt.show()"),
        ("md", "## Household spend is very uneven"),
        ("code", "spend = sql('select cast(net_sales as double) s, was_contacted from mart_household_segment')\n"
                 "display(spend.groupby('was_contacted').s.describe().round(0))\n"
                 "fig, ax = plt.subplots()\n"
                 "for flag, colour, name in ((False, ORANGE, 'Never contacted'), (True, BLUE, 'Contacted')):\n"
                 "    ax.hist(spend.loc[spend.was_contacted == flag, 's'], bins=60, range=(0, 9000), histtype='step', lw=2, color=colour, label=name)\n"
                 "ax.set(title='Households by yearly spend', xlabel='Net sales ($)', ylabel='Households'); ax.legend(frameon=False); plt.show()"),
        ("md", "The two groups were different before any campaign. That is the central problem of notebook 2."),
        ("md", "## Do bigger spenders rely more on discounts?"),
        ("code", "from promolens.analyze import discount_correlation\ndiscount_correlation(con)"),
        ("md", "The rank correlation is close to zero. It is statistically detectable with this many households, "
               "but too small to matter."),
    ],
    "02_campaign_incrementality": [
        ("md", "# 2. Did the campaigns create extra sales?\nContacted households were chosen because they shop "
               "more. This notebook compares them with similar households and checks the method on dates when "
               "the true effect is zero."),
        ("code", SETUP + "\nfrom promolens.stats import incrementality as inc"),
        ("code", "panel, contacts, campaigns, households = (sql(f'select * from {t} order by all') for t in\n"
                 "    ('mart_campaign_panel', 'fact_campaign_contact', 'dim_campaign', 'dim_household'))\n"
                 "frame = inc.household_frame(panel, contacts, campaigns, households, campaign_id=18)\n"
                 "frame.groupby('treated')[['pre_spend', 'post_spend', 'change']].mean().round(2)"),
        ("md", "Campaign 18 is the largest. The gap after the campaign is large, but so was the gap before it.\n\n"
               "## Make the groups comparable\nStandardised gaps before and after weighting. Zero means equal averages."),
        ("code", "gaps = pd.DataFrame({'before': inc.standardised_gaps(frame), 'after': inc.standardised_gaps(frame, inc.balance_weights(frame))})\n"
                 "fig, ax = plt.subplots()\n"
                 "ax.scatter(gaps.before, gaps.index, color=ORANGE, label='Before weighting', zorder=3)\n"
                 "ax.scatter(gaps.after, gaps.index, color=BLUE, label='After weighting', zorder=3)\n"
                 "ax.axvline(0, color='#c2c2c2'); ax.set(title='Difference between contacted and other households', xlabel='Standard deviations'); ax.legend(frameon=False); plt.show()"),
        ("code", "effect = inc.estimate(frame)\nprint(effect)\nprint('95% interval', [round(v, 2) for v in effect.ci], 'p', round(effect.p_value, 3))"),
        ("md", "`effective_controls` matters: weighting leaves far fewer independent comparison households than the raw count."),
        ("md", "## All campaigns, and the placebo check\nThe 5-week model shows an effect on placebo dates, so "
               "it is biased. The 12-week model does not."),
        ("code", "pooled = pd.read_csv(settings.output_dir / 'tables' / 'campaign_effects_pooled.csv')\n"
                 "view = pooled[(pooled.outcome == 'change') & (pooled.group == 'All')]\n"
                 "view[['history_weeks', 'window', 'contacts', 'raw_gap', 'effect', 'ci_low', 'ci_high', 'p_value']].round(3)"),
        ("code", "effects = pd.read_csv(settings.output_dir / 'tables' / 'campaign_effects.csv')\n"
                 "fig, ax = plt.subplots(figsize=(8, 4.6))\nnames = 'Campaign ' + effects.campaign_id.astype(str)\n"
                 "ax.errorbar(effects.effect, names, xerr=1.96 * effects.se, fmt='o', color=BLUE)\n"
                 "ax.axvline(0, color='#c2c2c2'); ax.invert_yaxis(); ax.set(title='Estimated effect with 95% interval', xlabel='Dollars per household per week'); plt.show()\n"
                 "effects[['campaign_id', 'effect', 'p_value', 'p_adjusted', 'matched_effect']].round(3)"),
        ("md", "## Test design\nHouseholds needed for a randomised holdout, using the real variance of spend."),
        ("code", "pd.read_csv(settings.output_dir / 'tables' / 'holdout_test_design.csv').round(2)"),
        ("md", "**Limits.** Weighting removes differences we can measure. Households also receive other campaigns "
               "in the same weeks, so each estimate is the effect of one more campaign, not of marketing as a whole."),
    ],
    "03_retention_pricing_forecast": [
        ("md", "# 3. Retention, pricing and forecast"),
        ("code", SETUP + "\nfrom promolens.stats import churn, forecast, pricing"),
        ("md", "## Who stops shopping?\nTrained on households active at week 26, tested on those active at week 44."),
        ("code", "result = churn.fit(churn.snapshot(con, 26), churn.snapshot(con, 44))\n"
                 "display(pd.Series(result.metrics).round(3)); result.odds.round(3)"),
        ("md", "Odds ratios are per standard deviation. Shopping in few weeks and a long time since the last trip "
               "carry most of the signal. Several others have intervals that include 1."),
        ("code", "ax = result.deciles.plot.bar(x='risk_decile', y=['average_score', 'lapse_rate'], color=['#c2c2c2', BLUE], width=.8)\n"
                 "ax.set(title='Predicted and actual lapse rate by risk tenth', xlabel='Risk tenth (1 = highest)', ylabel='Rate'); ax.legend(['Predicted', 'Actual'], frameon=False); plt.show()"),
        ("md", "The model overstates risk in the top tenth. Use it to rank households, not as an exact probability."),
        ("md", "## Price and promotion"),
        ("code", "products = sql('select * from mart_product_week')\npricing.fit(products).round(3)"),
        ("code", "department = pricing.fit_by_department(products)\n"
                 "department[department.term == 'log_discount'][['department', 'estimate', 'ci_low', 'ci_high', 'products']].round(2)"),
        ("md", "Weeks with no sale of a product are missing, not zero, which probably pulls the estimates towards zero."),
        ("md", "## Forecast"),
        ("code", "daily = sql('select date_day, cast(sum(net_sales) as double) s from fact_sales group by 1 order by 1')\n"
                 "series = daily.set_index(pd.DatetimeIndex(daily.date_day)).s\n"
                 "tests = forecast.backtest(series); forecast.score(tests).round(4)"),
        ("md", "Calendar regression is better day by day. For four-week totals a simple weekday average does as well."),
        ("code", "ahead = forecast.forecast_next(series, tests, 'Calendar regression')\nfig, ax = plt.subplots()\n"
                 "ax.plot(series.index[-56:], series[-56:], color='#666666', label='Actual'); ax.plot(ahead.date_day, ahead.forecast, color=BLUE, label='Forecast')\n"
                 "ax.fill_between(ahead.date_day, ahead.low_80, ahead.high_80, color=BLUE, alpha=.2, lw=0)\n"
                 "ax.set(title='Daily net sales with 80% range', ylabel='Dollars', ylim=0); ax.legend(frameon=False); fig.autofmt_xdate(); plt.show()"),
    ],
}


def main() -> None:
    folder = PROJECT_ROOT / "notebooks"
    folder.mkdir(exist_ok=True)
    for name, cells in NOTEBOOKS.items():
        book = nbf.v4.new_notebook(metadata={"kernelspec": {
            "name": "python3", "display_name": "Python 3", "language": "python"}})
        for number, (kind, source) in enumerate(cells):
            cell = nbf.v4.new_markdown_cell(source) if kind == "md" else nbf.v4.new_code_cell(source)
            cell["id"] = f"{name[:2]}-{number:02d}"
            book.cells.append(cell)
        nbf.write(book, folder / f"{name}.ipynb")


if __name__ == "__main__":
    main()
