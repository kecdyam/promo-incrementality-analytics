# Architecture

## Flow

```mermaid
flowchart LR
    A[completejourney files<br/>8 files, pinned commit] -->|SHA-256 check, retries| B[data/raw]
    H[US holiday calendar] --> C
    B -->|store-local time, types| C[data/landing<br/>Parquet, one sales file per week]
    C --> D{12 source checks}
    D -->|critical failure| X[Stop]
    D -->|pass| E[(DuckDB star schema)]
    E --> F[7 marts]
    F --> G{11 quality tests}
    G -->|failure| X
    G -->|pass| I[10 SQL analyses]
    G -->|pass| J[Python models]
    I --> K[results.json and CSV tables]
    J --> K
    K --> L[Browser dashboard]
    K --> M[Summary documents]
    E --> N[Parquet extracts] --> P[Power BI project]
    J --> N
```

## Star schema

```mermaid
erDiagram
    dim_date ||--o{ fact_sales : date_day
    dim_household ||--o{ fact_sales : household_id
    dim_product ||--o{ fact_sales : product_id
    dim_store ||--o{ fact_sales : store_id
    dim_campaign ||--o{ fact_campaign_contact : campaign_id
    dim_household ||--o{ fact_campaign_contact : household_id
    dim_campaign ||--o{ fact_coupon_redemption : campaign_id
    dim_household ||--o{ fact_coupon_redemption : household_id
    dim_campaign ||--o{ bridge_campaign_product : campaign_id
    dim_product ||--o{ bridge_campaign_product : product_id
    dim_product ||--o{ fact_promotion : product_id
    dim_store ||--o{ fact_promotion : store_id
```

## Choices and trade-offs

| Choice | Why | Cost |
|---|---|---|
| DuckDB | No server, fast on tens of millions of rows, anyone can rerun it | One writer at a time |
| Plain SQL files run in order | Readable, no extra tool | No automatic lineage. With more models, dbt would be the next step |
| Sales load one week at a time in a transaction | A rerun is safe, and a late correction replaces one week with `--reload-week` | Dimensions and marts are rebuilt each run |
| Keys checked by tests, not constraints | DuckDB key indexes slow loading | Bad rows are caught after loading, before publishing |
| Source pinned to a commit and hash | Results cannot change silently | New source versions need a deliberate update |
| Raw data left out of Git | The data owner's terms are unclear | First run needs a download of about 39 MB |

## Failure handling

| Failure | What happens |
|---|---|
| Download fails or is corrupt | Retried with growing waits, then stops. No partial file is kept |
| Source breaks its contract | Stops before loading and names the check |
| One week fails to load | That week rolls back. Earlier weeks stay |
| A quality test fails | Stops before analysis. The command returns exit code 1 |
