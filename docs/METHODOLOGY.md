# Methods and limits

## Campaign effect

**Question.** How much more did contacted households spend because they were contacted?

**Why not compare averages?** Contacted households were chosen from better customers. Before campaign 18, for example, contacted households already differed by more than 0.7 standard deviations on every spend measure.

**Steps**

1. For each campaign with at least 100 contacts, measure households in the 12 weeks before the start and the 6 weeks after it. Keep households with at least one trip before the start.
2. Weight non-contacted households by entropy balancing, so their averages match contacted households on four blocks of past spend, trips, active weeks, discount rate, coupon use, share of spend on campaign products, earlier contacts and whether demographics exist.
3. Compare the change in weekly spend between the two groups.
4. Pool campaigns by number of contacts. Intervals come from resampling whole households 400 times and repeating the balancing each time.
5. Adjust the per-campaign p-values for multiple tests (Benjamini-Hochberg).

**How the design was chosen.** The first version used 5 weeks of history. On placebo dates 6 weeks before each campaign, it reported a significant "effect". The 12-week version did not, so it became the main model. The choice was made on the placebo result. Both are saved in `campaign_effects_pooled.csv`.

**Second method.** Nearest-neighbour matching is reported beside each estimate (`matched_effect`). It is noisier, and it differs in sign for some campaigns, which is further reason not to read single campaigns closely.

**Limits**

- Hidden reasons for being targeted could remain. The placebo test makes a large bias unlikely in the earlier window, but cannot rule one out later.
- Households receive overlapping campaigns. Each estimate is the effect of one more campaign on top of the rest.
- Weighting leaves far fewer effective comparison households than the raw count (about 145 for campaign 18).
- Campaigns 1 to 4, 6, 15, 21, 24 and 25 have fewer than 100 contacts. Campaigns 20, 22, 23, 26 and 27 lack a full window before or after.

## Churn model

Logistic regression with robust errors. Features use the 26 weeks up to a cutoff and the outcome uses the next 8. Trained at week 26, tested at week 44, so outcome windows do not overlap. Many households appear in both, so this tests the model on later behaviour, not on new households. The model overstates risk in the top tenth. Use it for ranking.

## Price and promotion model

Regression of log units on log shelf price, log loyalty-price ratio, display share and mailer share. It includes product and week effects, with errors clustered by product, for products sold in at least 40 weeks.

- Weeks with no sales are missing, not zero, which probably pulls estimates towards zero.
- Prices are averages of what panel households paid, so mix changes add noise.
- Display and mailer were not random. Read them as associations.
- The margin threshold (1 divided by elasticity) covers one item only. It ignores extra visits, stocking up, and supplier funding.

## Forecast

Three models compared on 13 rolling 28-day windows. The range uses the backtest's own errors. With one year of data, no yearly season can be learned.

## Segments and halves

Segment cut-offs are rules, not statistical clusters. "First 25 weeks" is weeks 2 to 26 and "second" is weeks 27 to 51, leaving out Christmas week. Price and volume effects use the midpoint formula, so they add up exactly.

## Data notes

- The package covers one year of a longer study. Its authors assigned 2017 dates. Holiday patterns line up (no trading on 25 December), but the true year is not known.
- Most households first seen in January were already customers. Their "cohort" is not a group of new customers.
- About two thirds of households have no demographics.
