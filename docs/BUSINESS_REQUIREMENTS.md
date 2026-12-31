# Business requirements

This is a portfolio project. The roles below are realistic, but no real company commissioned the work.

## Problem

A grocery chain sends coupon campaigns to selected loyalty households and gives loyalty-card prices on many products. The marketing report shows that contacted households spend several times more than others. Leadership wants to know whether the campaigns caused that before renewing the budget.

## Decisions to support

| # | Decision | Owner | Question | Where it is answered |
|---|---|---|---|---|
| 1 | Renew, change or test campaigns | Head of loyalty marketing | How much extra do contacted households spend because of a campaign? | `campaign_effects*.csv` |
| 2 | Cap campaign cost | Finance partner | What is the most a contact may cost? | `campaign_break_even.csv` |
| 3 | Set discount depth | Pricing manager | Where does discount money go, and does it pay back? | `q05`, `price_model.csv` |
| 4 | Aim retention work | CRM manager | Who is likely to stop shopping? | `churn_*.csv` |
| 5 | Review products and stores | Category and store managers | What slipped, and was it volume, price or range? | `q03`, `q08` |
| 6 | Plan the next month | Operations | What sales should we expect? | `forecast_*.csv` |

## Metric definitions

| Metric | Definition |
|---|---|
| Net sales | Dollars the retailer received, after loyalty and coupon-match discounts. Includes fuel. |
| Shelf value | Net sales + loyalty discount + coupon match |
| Retailer discount rate | (Loyalty discount + coupon match) / shelf value. Manufacturer coupons are excluded because the retailer is repaid. |
| Trip | One basket |
| Active household | At least one trip in the period |
| Lapsed | Active in the 8 weeks before a cutoff and no trip in the 8 weeks after it |
| Campaign effect | Change in weekly net sales of contacted households, minus the change in matched households, over 6 weeks |
| Retail week | Monday to Sunday. Week 1 and week 53 are partial and left out of comparisons |

## Rules

- Contact is the treatment. Redemption is a customer's choice and is never used to measure effect.
- Every causal estimate is shown with a 95% interval and a placebo result.
- Anything resting on an assumed margin says so.
- Missing demographics appear as "Not supplied" and are never filled in.

## Acceptance

1. One command rebuilds everything from the source files.
2. A failed critical check stops the run.
3. Rerunning changes no totals.
4. Every number in the summary documents comes from `results.json`.

## Out of scope

Profit, campaign cost, online sales, real-time data, and any claim about shoppers outside this panel.
