# SQL + Python Round Patterns — India

The most common technical rounds for Data roles in India. Unlike SWE roles which test DSA, data roles test SQL depth and Python data manipulation. This guide covers what to expect and how to prepare.

---

## SQL Round

### Format
- 60–90 minutes
- 2–4 problems, increasing difficulty
- Usually in a browser-based SQL editor (HackerRank, StrataScratch, custom)
- Some companies provide a dataset (CSV) and ask you to query it

### What Gets Tested

#### Level 1 — Filtering, Aggregation, JOINs
Every data role tests this. If you can't do this under pressure, nothing else matters.

```sql
-- Q: Find total revenue per product category for orders placed in Q1 2025
SELECT
    p.category,
    SUM(o.amount) AS total_revenue,
    COUNT(o.order_id) AS order_count
FROM orders o
JOIN products p ON o.product_id = p.product_id
WHERE o.order_date BETWEEN '2025-01-01' AND '2025-03-31'
  AND o.status = 'completed'
GROUP BY p.category
ORDER BY total_revenue DESC;
```

#### Level 2 — Window Functions (tested at 80%+ of product companies)
```sql
-- Q: Rank users by total spend within each city. Show top 3 per city.
WITH user_spend AS (
    SELECT
        u.city,
        u.user_id,
        u.name,
        SUM(o.amount) AS total_spend
    FROM users u
    JOIN orders o ON u.user_id = o.user_id
    GROUP BY u.city, u.user_id, u.name
),
ranked AS (
    SELECT *,
        DENSE_RANK() OVER (PARTITION BY city ORDER BY total_spend DESC) AS city_rank
    FROM user_spend
)
SELECT city, user_id, name, total_spend, city_rank
FROM ranked
WHERE city_rank <= 3;
```

#### Level 3 — Self-joins, Gaps & Islands, Sequence Problems
```sql
-- Q: Find users who placed orders on consecutive days (at least 3 days in a row)
WITH dated AS (
    SELECT DISTINCT user_id,
        order_date,
        order_date - ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_date) * INTERVAL '1 day' AS grp
    FROM orders
),
streaks AS (
    SELECT user_id, grp, COUNT(*) AS streak_len
    FROM dated
    GROUP BY user_id, grp
)
SELECT DISTINCT user_id
FROM streaks
WHERE streak_len >= 3;
```

#### Level 4 — Business Logic (what differentiates seniors)
```sql
-- Q: Month-over-month revenue growth rate, with rolling 3-month average
WITH monthly AS (
    SELECT
        DATE_TRUNC('month', order_date) AS month,
        SUM(amount) AS revenue
    FROM orders
    WHERE status = 'completed'
    GROUP BY 1
)
SELECT
    month,
    revenue,
    LAG(revenue) OVER (ORDER BY month) AS prev_month_revenue,
    ROUND((revenue - LAG(revenue) OVER (ORDER BY month))
          / LAG(revenue) OVER (ORDER BY month) * 100, 2) AS mom_growth_pct,
    ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0)
        AS rolling_3m_avg
FROM monthly
ORDER BY month;
```

### Company-Specific SQL Patterns

| Company | Signature SQL Patterns |
|---------|----------------------|
| **Swiggy** | Delivery ETA analysis, restaurant performance, cohort retention |
| **Razorpay** | Transaction analysis, fraud rates, merchant health metrics |
| **Flipkart** | Product funnel, cart abandonment, seller performance |
| **CRED** | Bill payment patterns, credit score cohorts, engagement |
| **Zerodha** | Trade analysis, portfolio performance, user behaviour |

---

## Python Round (Data Manipulation)

### Format
- 60–90 minutes
- Jupyter notebook or IDE (sometimes HackerRank with Python judge)
- 1–3 problems: data cleaning + analysis + one ML or stats problem
- Assessed on correctness + code quality + approach

### Common Problem Types

#### Type 1: Data Cleaning from Messy Input
```python
import pandas as pd
import numpy as np

def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean a raw transactions DataFrame.
    - Standardize column names
    - Parse dates
    - Handle nulls appropriately per column
    - Remove duplicates
    - Validate and cast types
    """
    # Standardize columns
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

    # Parse dates (handle multiple formats robustly)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce", dayfirst=True)

    # Amount: remove currency symbols, cast to float
    df["amount"] = (df["amount"].astype(str)
                    .str.replace(r"[₹$,\s]", "", regex=True)
                    .pipe(pd.to_numeric, errors="coerce"))

    # Drop rows missing critical fields
    df = df.dropna(subset=["user_id", "transaction_date", "amount"])

    # Flag outliers (don't blindly remove)
    q99 = df["amount"].quantile(0.99)
    df["is_outlier"] = df["amount"] > q99

    # Deduplicate on transaction_id
    df = df.drop_duplicates(subset=["transaction_id"], keep="last")

    return df.reset_index(drop=True)
```

#### Type 2: ETL Pipeline in Python
```python
import requests, json, pandas as pd
from datetime import datetime, timedelta
from pathlib import Path

def extract(api_url: str, start_date: str, end_date: str, api_key: str) -> list[dict]:
    """Extract records from a paginated REST API."""
    records = []
    page = 1
    while True:
        resp = requests.get(api_url, params={
            "start_date": start_date, "end_date": end_date,
            "page": page, "per_page": 100
        }, headers={"Authorization": f"Bearer {api_key}"}, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        batch = data.get("results", [])
        records.extend(batch)
        if not data.get("has_next_page"):
            break
        page += 1
    return records


def transform(records: list[dict]) -> pd.DataFrame:
    """Flatten, clean, and normalize extracted records."""
    df = pd.json_normalize(records)
    df["extracted_at"] = datetime.utcnow().isoformat()
    # ... cleaning logic
    return df


def load(df: pd.DataFrame, output_path: Path) -> None:
    """Append to parquet with partition by date."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(output_path, index=False)
    print(f"Loaded {len(df)} rows → {output_path}")


def run_pipeline(api_url: str, api_key: str, output_dir: Path):
    today = datetime.today().strftime("%Y-%m-%d")
    yesterday = (datetime.today() - timedelta(days=1)).strftime("%Y-%m-%d")
    raw = extract(api_url, yesterday, today, api_key)
    df = transform(raw)
    load(df, output_dir / f"data_{today}.parquet")
```

#### Type 3: Analysis + Visualization
```python
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

def analyse_funnel(df: pd.DataFrame) -> dict:
    """Calculate conversion funnel metrics."""
    stages = ["viewed", "added_to_cart", "checkout_started", "ordered"]
    counts = {stage: df[df["stage"] == stage]["user_id"].nunique() for stage in stages}

    # Step-by-step conversion rates
    conversions = {}
    for i in range(1, len(stages)):
        prev, curr = stages[i-1], stages[i]
        conversions[f"{prev}→{curr}"] = round(counts[curr] / counts[prev] * 100, 2)

    return {"counts": counts, "conversions": conversions,
            "overall_cvr": round(counts["ordered"] / counts["viewed"] * 100, 2)}
```

---

## Python + SQL Combined Rounds

Some companies (Swiggy, CRED) run a combined round where you write SQL to pull data and Python to analyse it. Pattern:

1. "Here's a schema. Write SQL to get X."
2. "Now load the results into a DataFrame and compute Y."
3. "Visualise Z. What do you observe? What would you investigate next?"

The last question is key — they're evaluating analytical thinking, not just code.

---

## Preparation Resources

| Resource | What For |
|----------|---------|
| [Mode SQL Tutorial](https://mode.com/sql-tutorial/) | Window functions, advanced SQL |
| [StrataScratch](https://www.stratascratch.com/) | SQL interview problems by company |
| [LeetCode Database Problems](https://leetcode.com/problemset/database/) | 50 SQL problems, medium difficulty |
| [Kaggle Python Course](https://www.kaggle.com/learn/pandas) | pandas fundamentals |
| [Pandas Exercises (GitHub)](https://github.com/guipsamora/pandas_exercises) | 100 pandas exercises |
| r/dataengineering, r/learnpython | Community tips |

---

## Common Mistakes in These Rounds

- ❌ **Writing correct SQL that's unreadable** — use CTEs, aliases, and formatting
- ❌ **Not handling NULL** — always think about what NULLs mean in the business context
- ❌ **Pandas chaining without explanation** — explain your logic as you go
- ❌ **Ignoring data quality** — always check `.shape`, `.dtypes`, `.isnull().sum()` first
- ❌ **Stopping at "it works"** — mention edge cases, discuss what you'd add with more time
