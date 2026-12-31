# Research: what employers ask for, and why this project

Checked 27 December 2026. Postings were read through a web-page summariser, some from stored copies, so confirm any posting before relying on it.

## 1. What 15 Bengaluru postings ask for

| Skill stated in the posting | Postings (of 15) | Where this project shows it |
|---|---|---|
| SQL | 14 | `sql/`: marts, 10 management queries, 11 quality tests |
| Stakeholder communication | 14 | Executive summary, recommendations, dashboards |
| Python or R | 11 | `src/promolens`, unit tests |
| Statistics | 9 | Causal model, regression, churn, forecast |
| BI tool | 7 | Power BI project, browser dashboard |
| Cloud or big data | 6 | **Not covered.** 20.9M rows run on one machine |
| Excel | 5 | **Not covered** |
| ETL or pipelines | 4 | Checksummed download, incremental load, quality gates |
| A/B testing | 3 | Holdout test design with real variance |
| Data modelling | 2 | Star schema |

The sample is small and Amazon supplies 4 of the 15, so treat the counts as a guide.

### Postings read

| Company | Role | Years asked | Posted | Link |
|---|---|---|---|---|
| Amazon | Business Analyst Support, IES Titan | not stated | 13 Dec 2026 | [link](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/102851975-business-analyst-support-ies-titan) |
| Capgemini | Data Analyst | not stated | 1 Dec 2026 | [link](https://careers.capgemini.com/job/Bangalore-Data-Analyst/1462118533/) |
| Flipkart | Analyst Bizfin | 2-5 | "1 month ago" | [link](https://www.jobaaj.com/job/flipkart-analyst-bizfin-bengaluru-karnataka-india-2-to-5-years-2146103) |
| Amazon | Business Analyst II, RPE Agentic Solutions | not stated | 4 Nov 2026, closed | [link](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/98985502-business-analyst-ii-rpe-agentic-solutions) |
| Walmart | Senior, Data Analyst | 3-6 | 9 Oct 2026, closed | [link](https://jobs.anitab.org/companies/walmart/jobs/96424275-ind-senior-data-analyst) |
| Amazon | Business Analyst I, WHS WESE | not stated | 7 Oct 2026, closed | [link](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/96054339-business-analyst-i-whs-wese) |
| Amazon | Business Analyst, In Stores BI | not stated | 9 Sep 2026, closed | [link](https://jobs.anitab.org/companies/amazon-3-60ad394d-c673-4474-9694-344b0cae748f/jobs/92636223-business-analyst-in-stores-bi) |
| Microsoft | Business Analyst II | 3+ | 10 Aug 2026, closed | [link](https://jobs.anitab.org/companies/microsoft-2/jobs/89373473-business-analyst-ii) |
| Flipkart | Data Analyst, Audit | conflicting (0-3 and 6) | 05/02/2026 | [link](https://getmereferred.com/job-listing/data-analyst-audit-flipkart-bengaluru-to-3-years-experience-89c29aa6-b15b-4e56-adaf-e8a36deb05c6) |
| PhonePe | Business Analyst | 2-5 | no date | [link](https://job-boards.greenhouse.io/phonepe/jobs/7354586003) |
| Meesho | Senior Business Analyst | 2+ | no date | [link](https://jobs.lever.co/meesho/c1868968-e889-4579-b9cf-40a41e7f61b1) |
| Uber | Applications Developer I (Data Analyst 1) | 2-4+ | no date | [link](https://www.uber.com/careers/list/160455/) |
| Target India | Data Analyst | 2-6 | no date | [link](https://indiajobs.target.com/job/bengaluru/data-analyst/34386/83191463104) |
| Target India | Sr Data Analyst | 5-8 total, 3-5 relevant | no date | [link](https://indiajobs.target.com/job/bengaluru/sr-data-analyst/34386/92425325744) |
| Swiggy | Business Analyst | 2-4 | "1 year ago", closed | [link](https://www.jobaaj.com/job/swiggy-swiggy-business-analyst-bangalore-2-to-4-years-984359) |

**Deloitte:** five Bengaluru pages were opened. All were marked filled and had no description.

## 2. What interviews test

Four self-reported accounts were found. That is thin evidence.

| Company | Reported | Topics |
|---|---|---|
| [Flipkart, Data Analyst](https://prachub.com/interview-experiences/sql-window-functions-and-a-product-metrics-case-36372) | Oct 2026 | Joins, nulls, window ranking; choosing and defending a metric |
| [Swiggy, Business Analyst](https://prachub.com/interview-experiences/swiggy-business-analyst-hackerrank-sql-and-experimentation-interviews-10627) | Sep 2026 | Timed SQL test, outliers and nulls in Python, hypothesis and A/B tests, root-cause case |
| [Flipkart, Executive Data Analyst](https://www.glassdoor.com/Interview/Flipkart-Interview-E300494-RVW100883426.htm) | Oct 2024 | Excel and SQL |
| [Deloitte, Data Analyst](https://www.glassdoor.co.in/Interview/Deloitte-Interview-E2763-RVW102421764.htm) | Jan 2026 | Graduate process, no technical detail |

No account was found for Amazon, Walmart, Uber or Microsoft, and none that confirms Power BI questions.

## 3. Five options compared

Scores are the author's judgement, from 1 (weak) to 5 (strong).

| Option | Business value | SQL depth | Statistics | Data and licence | Total |
|---|---|---|---|---|---|
| **Campaign incrementality** (Complete Journey) | 5 | 5 | 5 | 3 | **18** |
| Customer value and returns ([UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii)) | 4 | 3 | 3 | 5 | 15 |
| Delivery performance ([Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)) | 4 | 5 | 3 | 3 | 15 |
| Store demand forecasting ([M5 Walmart](https://github.com/Mcompetitions/M5-methods)) | 4 | 3 | 4 | 2 | 13 |
| Uplift modelling ([Criteo](https://huggingface.co/datasets/criteo/criteo-uplift)) | 3 | 1 | 5 | 3 | 12 |

**Why the first won:** it has related tables from several systems, a real decision about spending, and an obvious answer that turns out to be wrong. Online Retail II has a cleaner licence but one table and no campaigns. Criteo is randomised but has anonymous features, so there is no business story. Olist details come partly from general knowledge, because its page did not load fully.

## 4. Earlier work on the same question

- [Guan, Atlas and Vadiveloo (2018)](https://pmc.ncbi.nlm.nih.gov/articles/PMC6238299) used the two-year version of this data and difference-in-differences. They warn that targeting on past purchases may bias effects upward. This project adds matching on history and a placebo test.
- [Langen and Huber (2022)](https://ar5iv.labs.arxiv.org/html/2204.10820), using another retailer's data, found a sales lift in two of five coupon categories.
- [Venkatesan and Farris, summarised by Darden (2012)](https://news.darden.virginia.edu/2012/04/27/coupons-make-money/) report that households that never redeemed produced 60% of the lift. That is why contact, not redemption, is the treatment here.
