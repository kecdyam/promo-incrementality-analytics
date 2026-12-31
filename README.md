# PromoLens: did the coupon campaigns work?

Households that received a grocer's coupon campaigns spent **$37 more a week** than those that did not. This project asks how much of that the campaigns caused. The estimate is **$1.17, with a 95% interval from -$0.95 to $3.05**. The rest was mostly there before, because better customers were chosen.

It covers the full path: raw files, tested pipeline, star schema, SQL analysis, causal model, Power BI project and a recommendation.

![Dashboard](docs/images/dashboard.png)

## Findings

| Question | Answer |
|---|---|
| Did campaigns create extra sales? | No clear lift. None of 13 campaigns stands out after adjusting for multiple tests |
| Can the method be trusted? | On dates before the campaigns, where the true answer is zero, it gives -$0.03 |
| Where does discount money go? | $791,651 on loyalty prices, $4,543 on coupon matching |
| Who drives sales? | 31% of households bring in 67% of net sales |
| Who is about to leave? | The riskiest fifth of active households held 74% of those who stopped shopping |

**Recommendation:** run a randomised holdout before renewing the budget. It needs about 2,750 households to detect a 5% lift.

Read the [executive summary](docs/EXECUTIVE_SUMMARY.md) and [recommendations](docs/RECOMMENDATIONS.md).

## The most useful part

The first model reported a significant lift of $2.83 a week. Run on dates *before* the campaigns, it still reported $3.61. It was measuring who was targeted, not what the campaign did. Matching on 12 weeks of shopping history instead of 5 removed the false effect. Both versions are kept in the results. See [methods and limits](docs/METHODOLOGY.md).

## Run it

You need Python 3.12 or later and an internet connection for the first run. It downloads 39 MB and takes about 2 minutes.

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install --no-deps -e .
python -m promolens run
```

**macOS or Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install --no-deps -e .
python -m promolens run
```

Then open `dashboard/index.html` in a browser. A finished copy is already included.

| Command | What it does |
|---|---|
| `python -m promolens run` | Everything. Later runs load only new weeks |
| `python -m promolens run --full-refresh` | Rebuild the warehouse from empty |
| `python -m promolens warehouse --reload-week 20` | Reload one corrected week |
| `python -m pytest` | 32 tests on a small synthetic shop, no download |
| `python scripts/build_notebooks.py` | Rewrite the notebooks (then run them in Jupyter, or use `make notebooks`) |
| `docker build -t promolens . && docker run -v "$PWD/data:/app/data" promolens` | Run in Docker (not tested yet) |

Settings can be changed by copying `.env.example` to `.env`.

## Data

Real purchases from the [Complete Journey](https://github.com/bradleyboehmke/completejourney) study by 84.51°.

| | Rows |
|---|---|
| Sales lines | 1,469,307 |
| Promotion records | 20,940,529 |
| Trips | 155,848 |
| Households | 2,469 |
| Campaigns | 27 |

A US holiday calendar is added from a second source. Raw data is not included here. See [data source and terms](DATA_LICENSE.md).

## What is inside

```text
src/promolens/     pipeline, statistical models, command line
sql/               staging, warehouse, marts, analysis, quality tests
notebooks/         three executed notebooks
powerbi/           Power BI project: model, 36 measures, 5 pages
dashboard/         self-contained browser dashboard
outputs/           result tables and results.json
tests/             unit and end-to-end tests
scripts/           generators for Power BI, notebooks and reference documents
docs/              see below
```

| Document | |
|---|---|
| [Business requirements](docs/BUSINESS_REQUIREMENTS.md) | Decisions, metrics, acceptance |
| [Architecture](docs/ARCHITECTURE.md) | Diagrams and trade-offs |
| [Data dictionary](docs/DATA_DICTIONARY.md) | Every table and column |
| [Query optimisation](docs/QUERY_OPTIMISATION.md) | Three rewrites, timed |
| [Research](docs/RESEARCH.md) | Job postings and project choice |

## Limits

- Campaigns were targeted, not randomised, so hidden differences could remain.
- There is no cost or margin data. Nothing here is profit.
- One year of one retailer
