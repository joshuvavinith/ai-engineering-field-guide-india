# Data Engineer — India (2025–26)

> Data-backed role guide. Updated based on job description analysis.

---

## What the Role Means in India

Data Engineering is one of the most consistently in-demand roles in India's tech market — it powers everything from Swiggy's real-time delivery ETAs to Razorpay's fraud detection pipelines. Unlike ML Engineering, which is cyclically hyped, Data Engineering demand has been steady and growing for 5+ years.

In India, the role bifurcates clearly:

**Pipeline-first DE (most common):** Building and maintaining ETL/ELT pipelines, moving data from sources to warehouses. Dominant at service companies and GCCs.

**Platform DE (higher value):** Building the infrastructure — feature stores, streaming platforms, data quality frameworks — that other data roles depend on. Dominant at unicorns and product companies.

---

## Core Responsibilities

Based on JD analysis across 200+ Data Engineer postings in India:

- **Design and build data pipelines** — batch (Airflow/Spark) and real-time (Kafka/Flink)
- **Data modelling** — dimensional modelling, dbt transformations, data vault at scale
- **Data quality & observability** — writing data contracts, monitoring pipelines, SLA ownership
- **ETL/ELT from heterogeneous sources** — APIs, databases, CDC, file dumps
- **Warehouse management** — BigQuery, Redshift, Snowflake schema design + cost optimization
- **Collaborate with ML Engineers** — build feature pipelines that feed models
- **Data cataloguing & lineage** — metadata management (DataHub, Apache Atlas)

---

## Top Skills Demanded (India Market)

### Must-Have (appear in >70% of JDs)

| Skill | Why It Matters |
|-------|----------------|
| **Python** | Pipeline logic, data transformation, testing |
| **SQL** | Advanced queries, performance tuning, data validation |
| **Apache Spark / PySpark** | Large-scale batch processing |
| **Apache Kafka** | Real-time data streaming |
| **Apache Airflow** | Pipeline orchestration |
| **Cloud (AWS / GCP / Azure)** | S3, GCS, ADLS; Glue, Dataflow, Data Factory |
| **Docker** | Packaging and deploying pipelines |

### High Priority (appear in 40–70% of JDs)

| Skill | Notes |
|-------|-------|
| **dbt** | Growing fast — analytics engineering layer |
| **Kubernetes** | Production pipeline deployment |
| **Snowflake / BigQuery / Redshift** | Cloud DWH of choice depends on company |
| **Delta Lake / Apache Iceberg** | Table formats for lakehouse architecture |
| **Databricks** | Common in analytics-heavy companies |

### Differentiators (appear in <40% but command premium)

| Skill | Notes |
|-------|-------|
| **Apache Flink** | Real-time streaming beyond Kafka |
| **Great Expectations / Soda** | Data quality tooling |
| **DataHub / OpenMetadata** | Data cataloguing |
| **Terraform** | IaC for data infrastructure |
| **Feature Store (Feast, Tecton)** | ML-adjacent DE work |

---

## The ETL / ELT Deep Dive

### ETL vs ELT in India's Market

| | ETL | ELT |
|---|---|---|
| Pattern | Transform before load | Load raw, transform in warehouse |
| Tools | Informatica, Talend, AWS Glue, custom Spark | dbt, Snowflake, BigQuery |
| Prevalence | Service companies, legacy setups | Modern product companies |
| Skill signal | Older stack — still valuable for GCCs | Modern — more valued at product companies |

Most new Data Engineer roles at Indian product companies are ELT-first — load raw data into a cloud DWH, transform with dbt. The Informatica/Talend ETL stack is still dominant at service companies and banking/insurance GCCs.

### Data Extraction Patterns

**API extraction:** REST/GraphQL polling, pagination handling, auth (OAuth2, API keys). Very common — every SaaS integration needs this.

**Database replication:** CDC (Change Data Capture) with Debezium + Kafka. Captures row-level changes without full table scans. Critical at scale.

**File-based ingestion:** S3/GCS file dumps (CSV, Parquet, JSON). Still common in B2B data sharing.

**Web scraping:** Used in price intelligence, competitive analysis, marketplace data. Playwright + BeautifulSoup + proxy management.

**Event streams:** Kafka consumers — real-time clickstreams, payment events, order events. Core skill for e-commerce and fintech DEs.

---

## Data Cleaning & Quality

The unglamorous but critical part of the job. Companies that take this seriously (Flipkart, PhonePe, Zerodha) are a good signal.

### Common Cleaning Patterns

```python
# Null handling strategy depends on context
df["city"] = df["city"].fillna("unknown")       # impute
df = df.dropna(subset=["user_id", "amount"])    # drop on critical fields

# Type normalization
df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
df["created_at"] = pd.to_datetime(df["created_at"], utc=True)

# Deduplication
df = df.drop_duplicates(subset=["transaction_id"], keep="last")

# Outlier flagging (not blind removal)
q99 = df["amount"].quantile(0.99)
df["is_outlier"] = df["amount"] > q99
```

### Data Quality Frameworks

**Great Expectations:** Define expectations on DataFrames, run as pipeline gates.
**dbt tests:** `not_null`, `unique`, `accepted_values`, `relationships` — built into dbt.
**Soda Core:** SQL-based checks, lightweight.

---

## Salary Ranges (2025–26)

| Level | Experience | Bengaluru | Rest of India |
|-------|------------|-----------|---------------|
| Junior | 0–2 years | ₹6–12 LPA | ₹5–9 LPA |
| Mid | 3–5 years | ₹14–28 LPA | ₹10–20 LPA |
| Senior | 6–9 years | ₹28–50 LPA | ₹20–38 LPA |
| Staff/Lead | 10+ years | ₹50–80 LPA | ₹35–60 LPA |

**Specialisation premiums:**
- Streaming/Kafka expertise: +15–25%
- ML feature pipeline experience: +20–30%
- Platform ownership (built the infrastructure, not just used it): +25–40%

---

## Interview Patterns for Data Engineers

### What Indian Companies Test

**SQL Round (90% of interviews):**
- Window functions (ROW_NUMBER, LAG, LEAD, RANK)
- CTEs and recursive CTEs
- Query optimization (EXPLAIN ANALYZE, indexing)
- Business logic queries: cohort analysis, funnel analysis, retention

**Coding Round:**
- Python data manipulation (pandas, not always algorithmic DSA)
- Write a pipeline class from scratch
- Parse and transform a JSON/CSV feed

**System Design (senior roles):**
- Design a real-time fraud detection pipeline
- Design a data warehouse for an e-commerce company
- Design a feature store for a recommendation system

**Concepts:**
- CAP theorem applied to data systems
- Exactly-once semantics in Kafka
- Partitioning strategies in Spark
- Slowly Changing Dimensions (SCD Type 1/2/3)
- Data mesh vs. data warehouse architecture

---

## Learning Path for Data Engineers

**Fresher (0–6 months):**
1. Python fundamentals + pandas deeply
2. SQL — window functions, CTEs, indexing
3. One cloud platform (GCP is easiest to start — BigQuery + Cloud Storage free tier)
4. Build a project: ingest a public API → store in PostgreSQL → query + visualize

**Junior → Mid (6–18 months):**
1. Apache Spark — PySpark deeply (follow the Databricks free training)
2. Apache Airflow — build a real DAG, not just tutorials
3. Kafka basics — produce and consume events
4. dbt — model a dataset in dbt, write tests

**Mid → Senior (2–4 years):**
1. Streaming systems — Kafka Streams or Flink
2. Data quality — Great Expectations in a real pipeline
3. Cloud data warehouse deep dive — BigQuery or Snowflake internals
4. Infrastructure — Terraform for data infra
