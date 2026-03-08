"""
generate_role_pages.py
Generates data-backed role pages from real scraped job data.
Outputs markdown files to role/ directory.

Roles covered:
- data-engineer
- data-analyst  
- ml-engineer
- data-scientist
- genai-engineer
- mlops-engineer

Usage:
    python job-market/src/analyze/generate_role_pages.py
    python job-market/src/analyze/generate_role_pages.py --role ml-engineer
"""

import argparse, json, re
from collections import Counter
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"
ROLE_DIR   = REPO_ROOT / "role"
ROLE_DIR.mkdir(parents=True, exist_ok=True)

ROLE_META = {
    "data-engineer": {
        "title":       "Data Engineer",
        "emoji":       "⚙️",
        "tagline":     "The backbone of every data-driven company in India",
        "description": (
            "Data Engineers build and maintain the pipelines that move, "
            "transform, and store data at scale. In India, this is the most "
            "in-demand AI/data role — powering everything from Swiggy's "
            "real-time order tracking to Flipkart's demand forecasting."
        ),
        "alt_titles":  ["Data Pipeline Engineer", "Analytics Engineer", "ETL Developer",
                        "DataOps Engineer", "Big Data Engineer"],
        "not_to_confuse": "Data Scientist (builds models) or Data Analyst (builds reports)",
    },
    "data-analyst": {
        "title":       "Data Analyst",
        "emoji":       "📊",
        "tagline":     "Turning raw data into business decisions",
        "description": (
            "Data Analysts answer business questions with data. They write SQL, "
            "build dashboards, and present insights to stakeholders. In India, "
            "this is the most accessible entry point into data careers — 63% of "
            "DA roles are fresher/junior."
        ),
        "alt_titles":  ["Business Analyst", "BI Analyst", "Product Analyst",
                        "Marketing Analyst", "Operations Analyst"],
        "not_to_confuse": "Data Scientist (builds predictive models) or Data Engineer (builds pipelines)",
    },
    "ml-engineer": {
        "title":       "ML Engineer",
        "emoji":       "🤖",
        "tagline":     "Productionising machine learning at scale",
        "description": (
            "ML Engineers bridge the gap between research and production. They "
            "take models built by data scientists and make them fast, reliable, "
            "and scalable. In India, this role is growing fast — especially at "
            "unicorns and GCCs building AI-first products."
        ),
        "alt_titles":  ["Machine Learning Engineer", "AI/ML Engineer",
                        "Applied ML Engineer", "Deep Learning Engineer"],
        "not_to_confuse": "Data Scientist (experiments/researches) or MLOps Engineer (infrastructure focus)",
    },
    "data-scientist": {
        "title":       "Data Scientist",
        "emoji":       "🔬",
        "tagline":     "Extracting insight and building predictive models",
        "description": (
            "Data Scientists combine statistics, domain knowledge, and ML to "
            "solve complex business problems. In India, the role spans a wide "
            "spectrum — from SQL-heavy analytics at service companies to "
            "cutting-edge modelling at product unicorns."
        ),
        "alt_titles":  ["Applied Scientist", "Research Scientist",
                        "Quantitative Analyst", "AI Scientist"],
        "not_to_confuse": "ML Engineer (deploys models) or Data Analyst (descriptive analytics)",
    },
    "genai-engineer": {
        "title":       "GenAI Engineer",
        "emoji":       "✨",
        "tagline":     "Building with large language models",
        "description": (
            "GenAI Engineers build applications powered by LLMs — chatbots, "
            "RAG systems, AI agents, and more. This is the fastest-growing role "
            "in India's tech market. 30.8% of all job postings now mention RAG, "
            "up from near zero two years ago."
        ),
        "alt_titles":  ["LLM Engineer", "AI Engineer", "Prompt Engineer",
                        "Conversational AI Engineer", "Foundation Model Engineer"],
        "not_to_confuse": "ML Engineer (classical ML focus) or Research Engineer (model training)",
    },
    "mlops-engineer": {
        "title":       "MLOps Engineer",
        "emoji":       "🔧",
        "tagline":     "Keeping ML systems reliable in production",
        "description": (
            "MLOps Engineers build the infrastructure that makes ML models "
            "reproducible, monitorable, and scalable. It's a relatively new "
            "role in India — mostly found at mature AI teams in unicorns and GCCs."
        ),
        "alt_titles":  ["ML Platform Engineer", "AI Infrastructure Engineer",
                        "ML DevOps Engineer", "Model Ops Engineer"],
        "not_to_confuse": "Data Engineer (data pipelines) or ML Engineer (model building)",
    },
}

SENIORITY_SALARY = {
    "fresher": "₹4–8 LPA",
    "junior":  "₹8–16 LPA",
    "mid":     "₹16–32 LPA",
    "senior":  "₹30–55 LPA",
    "staff":   "₹55–90 LPA",
}

COMPANY_TYPE_NOTES = {
    "unicorn": "Best tech stack, ownership culture, 2–3 week hiring process",
    "gcc":     "Best pay, US/UK work culture, 4–8 week process",
    "startup": "Cutting-edge AI, ESOPs, fast 1–2 week hiring",
    "service": "Structured growth, large teams, process-heavy",
    "faang":   "Highest comp, hardest interviews, global impact",
}


def load_data():
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            df = pd.read_parquet(p)
            break
    else:
        raise FileNotFoundError("No processed parquet found.")

    df = df[~df["is_duplicate"] & (df["source"] != "sample")].copy()
    df["skills_list"] = df["skills_extracted"].apply(
        lambda x: json.loads(x) if isinstance(x, str) and x.startswith("[") else []
    )
    return df


def get_role_stats(df: pd.DataFrame, role: str) -> dict:
    rdf = df[df["role_family"] == role].copy()
    total = len(rdf)
    if total == 0:
        return {}

    # Skills
    all_skills = []
    for sl in rdf["skills_list"]:
        all_skills.extend(sl)
    skill_counts = Counter(all_skills)
    top_skills = [(s, c, round(c/total*100)) for s, c in skill_counts.most_common(20)]

    # Split required vs preferred by frequency
    required  = [(s, p) for s, c, p in top_skills if p >= 40]
    preferred = [(s, p) for s, c, p in top_skills if 15 <= p < 40]

    # Seniority
    sen = rdf["seniority"].value_counts().to_dict()

    # Experience
    exp_vals = rdf["experience_min_years"].dropna()
    exp_median = round(exp_vals.median(), 1) if len(exp_vals) > 0 else None
    exp_range  = f"{int(exp_vals.min())}–{int(exp_vals.max())} years" if len(exp_vals) > 1 else None

    # Cities
    cities = rdf["location_city"].value_counts().head(5).to_dict()
    cities = {k: v for k, v in cities.items() if k.strip()}

    # Company types
    ct = rdf["company_type"].value_counts().to_dict()

    # Top companies
    top_companies = rdf["company"].value_counts().head(8).to_dict()
    top_companies = {k: v for k, v in top_companies.items() if k.strip()}

    # Sources
    sources = rdf["source"].value_counts().to_dict()

    return {
        "total":         total,
        "required":      required,
        "preferred":     preferred,
        "top_skills":    top_skills,
        "seniority":     sen,
        "exp_median":    exp_median,
        "exp_range":     exp_range,
        "cities":        cities,
        "company_types": ct,
        "top_companies": top_companies,
        "sources":       sources,
    }


def pct_bar(pct: int, width: int = 20) -> str:
    filled = round(pct / 100 * width)
    return "█" * filled + "░" * (width - filled)


def generate_role_page(role: str, stats: dict, meta: dict) -> str:
    title    = meta["title"]
    emoji    = meta["emoji"]
    tagline  = meta["tagline"]
    desc     = meta["description"]
    total    = stats.get("total", 0)

    lines = [
        f"# {emoji} {title}",
        f"",
        f"> {tagline}",
        f"",
        f"{desc}",
        f"",
        f"---",
        f"",
        f"## 📌 At a Glance",
        f"",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Job postings analysed | **{total}** (India, March 2026) |",
    ]

    # Seniority
    sen = stats.get("seniority", {})
    entry = (sen.get("fresher", 0) + sen.get("junior", 0))
    entry_pct = round(entry / total * 100) if total else 0
    lines.append(f"| Entry-level openings | **{entry_pct}%** of postings |")

    # Experience
    if stats.get("exp_median"):
        lines.append(f"| Median experience required | **{stats['exp_median']} years** |")
    if stats.get("exp_range"):
        lines.append(f"| Experience range seen | {stats['exp_range']} |")

    # Top city
    cities = stats.get("cities", {})
    if cities:
        top_city = list(cities.keys())[0]
        top_city_pct = round(list(cities.values())[0] / total * 100) if total else 0
        lines.append(f"| Top hiring city | **{top_city}** ({top_city_pct}% of roles) |")

    # Alt titles
    lines += [
        f"| Also called | {', '.join(meta['alt_titles'][:3])} |",
        f"| Don't confuse with | {meta['not_to_confuse']} |",
        f"",
    ]

    # ── Skills ────────────────────────────────────────────────────────────────
    lines += [
        f"---",
        f"",
        f"## 🛠️ Skills",
        f"",
        f"Based on {total} real India job postings.",
        f"",
        f"### Must-Have (40%+ of postings)",
        f"",
    ]

    required = stats.get("required", [])
    if required:
        for skill, pct in required:
            lines.append(f"- **{skill}** — {pct}% of postings  `{pct_bar(pct)}`")
    else:
        lines.append("_Not enough data_")

    lines += [
        f"",
        f"### Good to Have (15–40% of postings)",
        f"",
    ]
    preferred = stats.get("preferred", [])
    if preferred:
        for skill, pct in preferred:
            lines.append(f"- **{skill}** — {pct}%  `{pct_bar(pct)}`")
    else:
        lines.append("_Not enough data_")

    # ── Seniority ─────────────────────────────────────────────────────────────
    lines += [
        f"",
        f"---",
        f"",
        f"## 👥 Seniority Distribution",
        f"",
        f"| Level | Jobs | % | Typical Salary |",
        f"|-------|------|---|----------------|",
    ]

    level_order = ["fresher", "junior", "mid", "senior", "staff"]
    for level in level_order:
        count = sen.get(level, 0)
        pct   = round(count / total * 100) if total else 0
        sal   = SENIORITY_SALARY.get(level, "—")
        if count > 0:
            lines.append(f"| {level.title()} | {count} | {pct}% | {sal} |")

    # ── Where to find jobs ────────────────────────────────────────────────────
    ct = stats.get("company_types", {})
    lines += [
        f"",
        f"---",
        f"",
        f"## 🏢 Where Are the Jobs?",
        f"",
        f"### By Company Type",
        f"",
        f"| Company Type | Jobs | Notes |",
        f"|-------------|------|-------|",
    ]

    for ctype in ["service", "gcc", "unicorn", "startup", "faang", "other"]:
        count = ct.get(ctype, 0)
        if count == 0:
            continue
        note = COMPANY_TYPE_NOTES.get(ctype, "")
        lines.append(f"| {ctype.title()} | {count} | {note} |")

    # Top companies
    top_cos = stats.get("top_companies", {})
    if top_cos:
        lines += [
            f"",
            f"### Top Hiring Companies",
            f"",
        ]
        for company, count in list(top_cos.items())[:8]:
            lines.append(f"- **{company}** — {count} open roles")

    # Cities
    if cities:
        lines += [
            f"",
            f"### By City",
            f"",
            f"| City | Jobs | % |",
            f"|------|------|---|",
        ]
        for city, count in cities.items():
            pct = round(count / total * 100) if total else 0
            lines.append(f"| {city} | {count} | {pct}% |")

    # ── Career path ───────────────────────────────────────────────────────────
    lines += [
        f"",
        f"---",
        f"",
        f"## 🗺️ Career Path",
        f"",
    ]

    CAREER_PATHS = {
        "data-engineer": """
**Entry paths:**
- CS/IT graduate → Junior DE at service company → product company
- Data Analyst → learn Spark/Airflow → transition to DE
- Backend engineer → add data pipeline skills → DE

**Typical progression:**
```
Fresher/Trainee (0–1yr)
  → Junior DE (1–3yr) — own small pipelines
    → DE (3–6yr) — own data domains
      → Senior DE (6–10yr) — design systems
        → Staff/Principal DE (10yr+) — architecture
          → Data Engineering Manager / Head of Data
```

**Common lateral moves:** Analytics Engineer, ML Engineer, DataOps
""",
        "data-analyst": """
**Entry paths:**
- Any graduate with SQL + Excel + curiosity
- MBA with analytics focus
- Non-CS engineer who learned SQL/Python

**Typical progression:**
```
Data Analyst Trainee (0–1yr)
  → Junior DA (1–2yr) — own dashboards/reports
    → DA (2–4yr) — own business areas
      → Senior DA (4–7yr) — stakeholder management
        → Lead Analyst / Analytics Manager
          → Head of Analytics / Director
```

**Common lateral moves:** Data Scientist, Product Manager, Business Analyst
""",
        "ml-engineer": """
**Entry paths:**
- CS/IT + ML courses + portfolio projects
- Data Scientist who learned production engineering
- Software Engineer who upskilled in ML

**Typical progression:**
```
Junior ML Engineer (0–2yr)
  → ML Engineer (2–5yr) — own model lifecycle
    → Senior ML Engineer (5–8yr) — design ML systems
      → Staff ML Engineer (8yr+) — cross-team ML strategy
        → ML Engineering Manager / Head of ML
```

**Common lateral moves:** MLOps Engineer, Research Engineer, GenAI Engineer
""",
        "data-scientist": """
**Entry paths:**
- M.Tech/M.S. in CS/Stats/Math → DS role
- B.Tech + strong Kaggle portfolio
- Data Analyst → learn ML → transition

**Typical progression:**
```
Junior Data Scientist (0–2yr)
  → Data Scientist (2–5yr) — own problem areas
    → Senior DS (5–8yr) — mentor, lead projects
      → Principal DS / Lead DS (8yr+)
        → Head of Data Science / Chief Data Scientist
```

**Common lateral moves:** ML Engineer, Product Manager, Research Scientist
""",
        "genai-engineer": """
**Entry paths:**
- ML Engineer/Data Scientist + LLM upskilling
- Software Engineer + LangChain/RAG projects
- Any engineer with strong Python + GenAI portfolio

**Typical progression (role is new — paths still forming):**
```
Junior GenAI Engineer (0–2yr)
  → GenAI Engineer (2–4yr) — own AI features
    → Senior GenAI Engineer (4–7yr) — design AI systems
      → Staff / Principal GenAI Engineer
        → Head of AI / VP AI
```

**Common lateral moves:** ML Engineer, AI Product Manager, Research Engineer
""",
        "mlops-engineer": """
**Entry paths:**
- DevOps/SRE engineer + ML upskilling
- ML Engineer who shifted to infrastructure focus
- Data Engineer + ML pipeline experience

**Typical progression:**
```
Junior MLOps Engineer (0–2yr)
  → MLOps Engineer (2–5yr) — own ML platform components
    → Senior MLOps Engineer (5–8yr) — design ML platform
      → Staff MLOps / ML Platform Lead
        → Head of ML Platform / ML Infrastructure
```

**Common lateral moves:** Data Engineer, ML Engineer, Cloud Architect
""",
    }

    lines.append(CAREER_PATHS.get(role, "_Career path data coming soon._"))

    # ── Interview prep ────────────────────────────────────────────────────────
    INTERVIEW_SECTIONS = {
        "data-engineer": """
## 🎯 Interview Preparation

### What India Companies Test

| Round | What's Tested | Example |
|-------|--------------|---------|
| Online Assessment | SQL (2–3 medium/hard) + Python | Window functions, CTEs, complex joins |
| Technical 1 | Data pipeline design, tool knowledge | "Design a CDC pipeline for our orders table" |
| Technical 2 | System design | "Design Swiggy's real-time ETA data pipeline" |
| Case Study | Given messy data, solve a business problem | Find root cause of delivery delays |
| HR/Culture | Ownership mindset, communication | "Tell me about a pipeline you owned end-to-end" |

### Must-Know Topics
- **SQL**: Window functions, CTEs, query optimization, explain plans
- **Spark**: RDD vs DataFrame, partitioning, shuffles, optimization
- **Kafka**: Partitions, consumer groups, exactly-once semantics
- **Airflow**: DAGs, operators, XComs, backfilling
- **System design**: Lambda vs Kappa architecture, data modeling (Star/Snowflake)
- **Python**: PySpark, pandas, writing production-quality ETL code

### Common System Design Questions (India)
- Design a real-time order tracking pipeline (Swiggy/Zomato)
- Design a demand forecasting data pipeline (Flipkart/Meesho)
- Design a data warehouse for a fintech company (Razorpay/PhonePe)
- Design a feature store for an ML platform
""",
        "data-analyst": """
## 🎯 Interview Preparation

### What India Companies Test

| Round | What's Tested | Example |
|-------|--------------|---------|
| Online Assessment | SQL (medium) + statistics MCQ | Rolling averages, cohort analysis |
| Technical 1 | SQL live coding, Excel/BI tools | Write a query to find churned users |
| Case Study | Business problem + data analysis | "Here's 3 months of order data, find insights" |
| Presentation | Present findings to panel | Present your case study results |
| HR | Communication, business understanding | "How would you explain this to a non-technical stakeholder?" |

### Must-Know Topics
- **SQL**: Window functions, CTEs, date functions, subqueries
- **Statistics**: Mean/median/mode, distributions, A/B testing basics, p-values
- **BI Tools**: Power BI or Tableau (at least one)
- **Excel**: Pivot tables, VLOOKUP, basic formulas
- **Business metrics**: DAU/MAU, retention, churn, funnel analysis, LTV

### Common SQL Questions (India)
- Find the top 3 products by revenue per city (window functions)
- Calculate 7-day rolling average order value per customer
- Find customers who churned (no order in 30 days but ordered before)
- Month-over-month growth rate per category
""",
        "ml-engineer": """
## 🎯 Interview Preparation

### What India Companies Test

| Round | What's Tested | Example |
|-------|--------------|---------|
| DSA Round | LeetCode medium/hard | Graphs, DP — even for ML roles |
| ML Design | End-to-end ML system design | "Design a fraud detection system" |
| System Design | Scalable ML serving | "Design a real-time recommendation API" |
| ML Theory | Fundamentals, trade-offs | Bias-variance, regularization, metrics |
| Coding | ML implementation | Implement gradient descent from scratch |

### Must-Know Topics
- **DSA**: Arrays, graphs, DP — Razorpay/Swiggy test this heavily
- **ML fundamentals**: Loss functions, optimizers, regularization, overfitting
- **Deep learning**: Backprop, CNNs, RNNs, Transformers
- **Production ML**: Feature stores, model serving, monitoring, A/B testing
- **MLOps basics**: Docker, CI/CD for ML, MLflow
- **System design**: Low-latency inference, batch vs real-time, model versioning

### Common ML Design Questions (India)
- Design a fraud detection system for Razorpay
- Design a recommendation engine for Flipkart
- Design an ETA prediction system for Swiggy
- Design a content moderation system
""",
        "data-scientist": """
## 🎯 Interview Preparation

### What India Companies Test

| Round | What's Tested | Example |
|-------|--------------|---------|
| Online Assessment | SQL + stats MCQ | Hypothesis testing, probability |
| Technical 1 | ML fundamentals + Python | Feature engineering, model selection |
| Technical 2 | Case study / take-home | Build a demand forecasting model |
| Presentation | Present approach + findings | Present to panel of senior engineers |
| Director Round | Business impact, leadership | "How did this model improve the business?" |

### Must-Know Topics
- **Statistics**: Hypothesis testing, A/B testing, confidence intervals, Bayesian basics
- **ML**: Supervised/unsupervised algorithms, ensemble methods, neural networks
- **Feature engineering**: Encoding, scaling, handling missing data, feature selection
- **Model evaluation**: Precision/recall, AUC-ROC, RMSE, business metrics
- **SQL**: Always tested — even for senior DS roles at Flipkart/Swiggy
- **Python**: Pandas, scikit-learn, matplotlib — clean, documented code

### Common Case Study Themes (India)
- Demand forecasting for e-commerce (Flipkart Big Billion Day)
- Churn prediction for subscription products
- Credit risk scoring for fintech (CRED, Razorpay)
- Recommendation systems for marketplace sellers
""",
        "genai-engineer": """
## 🎯 Interview Preparation

### What India Companies Test

| Round | What's Tested | Example |
|-------|--------------|---------|
| Technical Screen | LLM architecture knowledge | "Explain attention mechanism" |
| Technical Deep Dive | RAG, fine-tuning, agents | "Design a RAG system for our docs" |
| Coding | Implement LLM components | Build a simple RAG pipeline |
| Take-Home | Working prototype | Build a chatbot over provided data |
| Founder/CTO | Vision alignment | "Why do you want to work on Indic AI?" |

### Must-Know Topics
- **LLM fundamentals**: Transformer architecture, attention, tokenization, context windows
- **RAG**: Chunking strategies, embedding models, vector databases, retrieval evaluation
- **Fine-tuning**: LoRA/QLoRA, RLHF, instruction tuning, when to fine-tune vs RAG
- **Agents**: Tool use, LangChain/LangGraph, ReAct pattern, multi-agent systems
- **Evaluation**: LLM evals, RAGAS, human evaluation, automated metrics
- **Production**: Latency optimization, caching, streaming, cost management

### Common Design Questions (India)
- Design a RAG system over a company's internal knowledge base
- Design an AI customer support agent for an e-commerce platform
- Design a document processing pipeline using LLMs
- How would you evaluate and improve RAG quality?
""",
        "mlops-engineer": """
## 🎯 Interview Preparation

### What India Companies Test

| Round | What's Tested | Example |
|-------|--------------|---------|
| Technical 1 | ML pipeline design | "Design a training + serving pipeline" |
| Technical 2 | Infrastructure / DevOps | Kubernetes, Docker, CI/CD |
| System Design | ML platform architecture | "Design a feature store from scratch" |
| Coding | Infrastructure as code | Write a Terraform config or Dockerfile |
| Culture | Reliability mindset | "How do you handle a model degrading in production?" |

### Must-Know Topics
- **MLOps fundamentals**: ML lifecycle, experiment tracking, model registry, deployment
- **Tools**: MLflow, Kubeflow, Seldon, BentoML, Ray Serve
- **Infrastructure**: Docker, Kubernetes, Helm, Terraform
- **CI/CD for ML**: GitHub Actions, automated retraining, model validation gates
- **Monitoring**: Data drift, model drift, feature drift, alerting
- **Cloud ML**: SageMaker, Vertex AI, Azure ML

### Common Design Questions (India)
- Design a feature store for a large ML platform
- Design a model retraining pipeline with automated quality gates
- Design an ML observability system
- How do you handle model rollbacks in production?
""",
    }

    lines.append(INTERVIEW_SECTIONS.get(role, ""))

    # ── Data sources ──────────────────────────────────────────────────────────
    sources = stats.get("sources", {})
    lines += [
        f"",
        f"---",
        f"",
        f"## 📋 Data Sources",
        f"",
        f"This page is generated from **{total} real India job postings** collected March 2026.",
        f"",
        f"| Source | Jobs |",
        f"|--------|------|",
    ]
    for src, count in sorted(sources.items(), key=lambda x: -x[1]):
        lines.append(f"| {src} | {count} |")

    lines += [
        f"",
        f"_Data collected via web scraping from Naukri, Indeed, Glassdoor, Adzuna._",
        f"_Skills extracted using regex + Gemini 2.0 Flash (LLM)._",
        f"",
        f"---",
        f"",
        f"*Last updated: March 2026 · [Contribute](https://github.com/alfi1/ai-engineering-field-guide-india)*",
    ]

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", type=str, default=None,
                        help="Single role to generate (e.g. ml-engineer)")
    args = parser.parse_args()

    print("[RolePages] Loading job data...")
    df = load_data()
    print(f"[RolePages] {len(df)} real jobs loaded")

    roles = [args.role] if args.role else list(ROLE_META.keys())

    for role in roles:
        meta  = ROLE_META.get(role)
        if not meta:
            print(f"[SKIP] Unknown role: {role}")
            continue

        stats = get_role_stats(df, role)
        if not stats:
            print(f"[SKIP] No data for role: {role}")
            continue

        print(f"\n[{role}] {stats['total']} jobs | "
              f"Top skills: {', '.join(s for s, p in stats['required'][:3])}")

        page = generate_role_page(role, stats, meta)

        # Save
        out_dir = ROLE_DIR / role
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / "README.md"
        out.write_text(page, encoding="utf-8")
        print(f"[{role}] Saved → {out}")

    # Generate index page
    print("\n[RolePages] Generating role index...")
    index_lines = [
        "# 🇮🇳 India AI/Data Roles — Overview",
        "",
        "Data-backed role guides built from **378 real India job postings** (March 2026).",
        "",
        "| Role | Jobs | Top Skills | Entry Level | Avg Exp |",
        "|------|------|-----------|------------|---------|",
    ]

    for role, meta in ROLE_META.items():
        stats = get_role_stats(df, role)
        if not stats:
            continue
        total    = stats["total"]
        top3     = ", ".join(s for s, p in stats["required"][:3]) or "—"
        sen      = stats.get("seniority", {})
        entry    = sen.get("fresher", 0) + sen.get("junior", 0)
        entry_pct = round(entry / total * 100) if total else 0
        exp      = f"{stats['exp_median']}yr" if stats.get("exp_median") else "—"
        index_lines.append(
            f"| [{meta['emoji']} {meta['title']}](./{role}/README.md) "
            f"| {total} | {top3} | {entry_pct}% | {exp} |"
        )

    index_lines += [
        "",
        "## India vs Global",
        "",
        "| Aspect | India | Global |",
        "|--------|-------|--------|",
        "| Most in-demand role | **Data Engineer** | AI Engineer |",
        "| Entry-level market | Large (63% of DA roles) | Small |",
        "| GenAI adoption | 37% of postings | 55%+ |",
        "| Salary transparency | Very low | Moderate |",
        "| Remote availability | ~10% | ~35% |",
        "",
        "---",
        "*Data collected March 2026. "
        "[Contribute](https://github.com/alfi1/ai-engineering-field-guide-india)*",
    ]

    index_out = ROLE_DIR / "README.md"
    index_out.write_text("\n".join(index_lines), encoding="utf-8")
    print(f"[RolePages] Index → {index_out}")
    print(f"\n[RolePages] Done. Role pages at: role/")


if __name__ == "__main__":
    main()
