# Data Analyst — India (2025–26)

> Data-backed role guide. The most misunderstood role in Indian tech.

---

## What the Role Actually Means

Data Analyst is the most title-inflated role in India. It ranges from:
- Excel + PowerPoint reporting at a traditional company (glorified BI work)
- to Python + SQL + A/B testing at a product company (essentially junior Data Scientist work)

**Read the JD carefully. The tech stack tells you everything:**
- JD says: Excel, Tableau, PowerBI only → reporting/BI role
- JD says: Python, SQL, statistics, A/B testing → analytical/product analytics role
- JD says: SQL, dbt, Looker → Analytics Engineering role (different career path)

---

## Sub-roles Within "Data Analyst"

### 1. Product Analyst
Works with product managers to measure feature impact, run A/B tests, and understand user behaviour.

**Skills:** SQL (heavy), Python (medium), A/B testing, funnel analysis, cohort analysis, Amplitude/Mixpanel.

**Where:** Swiggy, Zomato, CRED, Razorpay, growth-stage startups.

### 2. Business Analyst (Technical)
Translates business questions into data questions. Owns dashboards, ad-hoc analysis, stakeholder reporting.

**Skills:** SQL (heavy), Excel/Sheets, Tableau or PowerBI, clear communication.

**Where:** Everywhere — service companies, GCCs, product companies, banks.

### 3. Analytics Engineer
The bridge between DE and DA. Owns the dbt transformation layer, builds semantic models, ensures data quality.

**Skills:** SQL (expert), dbt, Looker/Metabase, Python (light), data modelling.

**Where:** Data-mature product companies (Flipkart, Zerodha, Freshworks).

### 4. Marketing Analyst
Owns performance marketing analytics — CAC, ROAS, attribution modelling, channel mix.

**Skills:** SQL, Google Analytics, Meta Ads API, Python (light), Excel.

**Where:** E-commerce, D2C brands, growth-heavy companies.

---

## Core Skills

### Must-Have

| Skill | Depth Needed |
|-------|-------------|
| **SQL** | Expert — window functions, CTEs, query optimization, subqueries |
| **Excel / Google Sheets** | Strong — pivot tables, VLOOKUP, basic VBA for some roles |
| **One BI tool** | Tableau, Power BI, or Looker — pick one and go deep |
| **Business communication** | Translating numbers into insights and decisions |

### High Priority (for product/tech companies)

| Skill | Notes |
|-------|-------|
| **Python (pandas, numpy)** | For data manipulation beyond SQL |
| **Statistics** | Hypothesis testing, confidence intervals, sample size calculation |
| **A/B testing** | Test design, statistical significance, Bayesian vs. frequentist |
| **Funnel analysis** | Conversion, drop-off, cohort retention |

### Differentiators

| Skill | Notes |
|-------|-------|
| **dbt** | Analytics engineering path |
| **Causal inference** | Uplift modelling, difference-in-differences |
| **Python visualization** | Plotly, Seaborn for ad-hoc analysis |
| **Experiment design** | Multi-arm bandits, sequential testing |

---

## SQL Deep Dive — What India's Interviews Test

SQL is the single most tested skill for Data Analyst roles. Here are the patterns:

### Tier 1: Basic (you must know these cold)
```sql
-- Window functions
SELECT user_id, order_date,
    ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY order_date) AS order_rank,
    LAG(order_date) OVER (PARTITION BY user_id ORDER BY order_date) AS prev_order_date
FROM orders;

-- CTE for readability
WITH monthly_revenue AS (
    SELECT DATE_TRUNC('month', order_date) AS month,
           SUM(amount) AS revenue
    FROM orders
    WHERE status = 'completed'
    GROUP BY 1
)
SELECT month, revenue,
       revenue - LAG(revenue) OVER (ORDER BY month) AS mom_change
FROM monthly_revenue;
```

### Tier 2: Business logic (what product companies actually ask)
```sql
-- Retention cohort: users who placed an order in week 1 and returned in week 2
WITH week1_users AS (
    SELECT DISTINCT user_id
    FROM orders
    WHERE DATE_TRUNC('week', order_date) = '2024-01-01'
),
week2_orders AS (
    SELECT DISTINCT user_id
    FROM orders
    WHERE DATE_TRUNC('week', order_date) = '2024-01-08'
)
SELECT
    COUNT(w1.user_id) AS week1_users,
    COUNT(w2.user_id) AS retained_week2,
    ROUND(COUNT(w2.user_id) * 100.0 / COUNT(w1.user_id), 2) AS retention_rate
FROM week1_users w1
LEFT JOIN week2_orders w2 USING (user_id);
```

### Tier 3: Optimization (senior roles)
- EXPLAIN ANALYZE to read query plans
- Index selection (B-tree vs. hash vs. partial)
- Partition pruning in BigQuery/Snowflake
- Query rewriting to avoid N+1 patterns

---

## Data Extraction for Analysts

Analysts increasingly own light extraction — pulling data from APIs, Google Analytics, marketing platforms.

### Common extraction patterns for analysts:

**REST API → DataFrame:**
```python
import requests, pandas as pd

def fetch_api(url: str, api_key: str, params: dict = None) -> pd.DataFrame:
    headers = {"Authorization": f"Bearer {api_key}"}
    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()
    return pd.json_normalize(response.json()["data"])
```

**Google Sheets → DataFrame (common in Indian startups):**
```python
import gspread
from google.oauth2.service_account import Credentials

gc = gspread.service_account(filename="credentials.json")
sheet = gc.open("Revenue Dashboard").worksheet("Raw")
df = pd.DataFrame(sheet.get_all_records())
```

---

## Analysis Patterns You'll Build Repeatedly

### Cohort Retention Analysis
```python
import pandas as pd

def cohort_retention(df: pd.DataFrame, user_col="user_id",
                     date_col="order_date", period="W") -> pd.DataFrame:
    df[date_col] = pd.to_datetime(df[date_col])
    df["cohort"] = df.groupby(user_col)[date_col].transform("min").dt.to_period(period)
    df["period_number"] = (df[date_col].dt.to_period(period) - df["cohort"]).apply(lambda x: x.n)
    cohort_data = df.groupby(["cohort", "period_number"])[user_col].nunique().reset_index()
    cohort_sizes = cohort_data[cohort_data["period_number"] == 0].set_index("cohort")[user_col]
    cohort_data["retention"] = cohort_data.apply(
        lambda r: r[user_col] / cohort_sizes[r["cohort"]], axis=1
    )
    return cohort_data.pivot(index="cohort", columns="period_number", values="retention")
```

### A/B Test Evaluation
```python
from scipy import stats

def ab_test_significance(control: pd.Series, treatment: pd.Series,
                         alpha: float = 0.05) -> dict:
    t_stat, p_value = stats.ttest_ind(control, treatment)
    uplift = (treatment.mean() - control.mean()) / control.mean() * 100
    return {
        "control_mean": round(control.mean(), 4),
        "treatment_mean": round(treatment.mean(), 4),
        "uplift_pct": round(uplift, 2),
        "p_value": round(p_value, 4),
        "significant": p_value < alpha,
        "confidence_level": f"{int((1 - alpha) * 100)}%",
    }
```

---

## Salary Ranges (2025–26)

| Sub-role | 0–2 years | 3–5 years | 6+ years |
|----------|-----------|-----------|---------|
| Business Analyst (service co.) | ₹4–7 LPA | ₹7–14 LPA | ₹12–20 LPA |
| Product Analyst (product co.) | ₹6–12 LPA | ₹12–22 LPA | ₹20–35 LPA |
| Analytics Engineer | ₹8–14 LPA | ₹14–28 LPA | ₹25–45 LPA |
| Marketing Analyst | ₹4–8 LPA | ₹8–16 LPA | ₹14–25 LPA |

---

## Interview Questions

**SQL:**
- "Write a query to find the top 3 products by revenue in each category"
- "Find users who placed an order every week for the last 4 weeks"
- "Calculate 7-day rolling average GMV by city"

**Statistics / A/B Testing:**
- "How would you design an A/B test for a new checkout flow?"
- "If your A/B test shows p=0.04, what do you tell the PM?"
- "What's the difference between Type I and Type II errors?"

**Business Sense:**
- "Why might DAU go down after a feature launch that users seem to love?"
- "How would you measure the success of a loyalty program?"
- "We have two segments — power users and occasional users. What metrics matter for each?"
