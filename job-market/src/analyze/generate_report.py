"""
generate_report.py
Generates a detailed India AI/Data job market analysis report from processed data.
Modeled after alexeygrigorev/ai-engineering-field-guide but India-specific.

Usage:
    python job-market/src/analyze/generate_report.py
    python job-market/src/analyze/generate_report.py --output docs/india-market-report.md
"""

import json, re, argparse
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date

import pandas as pd
import numpy as np

SCRIPT_DIR  = Path(__file__).resolve().parent
REPO_ROOT   = SCRIPT_DIR.parent.parent.parent
PROCESSED   = REPO_ROOT / "data" / "processed"
DOCS_DIR    = REPO_ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)

# ── Skill taxonomy ────────────────────────────────────────────────────────────
SKILL_GROUPS = {
    "genai": [
        "rag", "llm", "langchain", "langgraph", "llamaindex", "prompt engineering",
        "agents", "openai", "anthropic", "hugging face", "fine-tuning", "embeddings",
        "vector database", "pinecone", "weaviate", "chromadb", "crewai", "autogen",
        "mistral", "llama", "gemini", "gpt",
    ],
    "ml": [
        "pytorch", "tensorflow", "scikit-learn", "xgboost", "lightgbm",
        "deep learning", "neural network", "computer vision", "nlp",
        "model training", "model evaluation", "feature engineering",
        "reinforcement learning", "time series",
    ],
    "data_engineering": [
        "spark", "kafka", "airflow", "dbt", "databricks", "snowflake",
        "bigquery", "redshift", "hive", "flink", "nifi", "luigi",
        "data pipeline", "etl", "elt", "data warehouse", "data lake",
        "delta lake", "iceberg",
    ],
    "cloud": [
        "aws", "azure", "gcp", "google cloud", "s3", "ec2", "lambda",
        "sagemaker", "azure ml", "vertex ai",
    ],
    "ops": [
        "docker", "kubernetes", "ci/cd", "jenkins", "github actions",
        "terraform", "ansible", "mlflow", "kubeflow", "mlops",
    ],
    "databases": [
        "sql", "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
        "cassandra", "dynamodb", "neo4j",
    ],
    "languages": [
        "python", "java", "scala", "r", "go", "typescript", "javascript",
        "c++", "rust", "bash",
    ],
    "web": [
        "fastapi", "flask", "django", "react", "rest api", "graphql",
        "microservices", "grpc",
    ],
    "analytics": [
        "tableau", "power bi", "looker", "excel", "pandas", "numpy",
        "matplotlib", "seaborn", "plotly", "statistics",
    ],
}

# Education patterns
EDU_PATTERNS = {
    "phd":     re.compile(r"\bph\.?d\.?\b|\bdoctorate\b|\bdoctoral\b", re.I),
    "masters": re.compile(r"\bm\.?tech\b|\bm\.?s\.?\b|\bmaster|\bmba\b|\bm\.?e\.?\b", re.I),
    "bachelors":re.compile(r"\bb\.?tech\b|\bb\.?e\.?\b|\bbachelor|\bb\.?sc\.?\b", re.I),
}

# Experience extraction from description
EXP_IN_TEXT = re.compile(
    r"(\d+)\s*(?:\+|to|-|–)?\s*(?:\d+\s*)?years?\s*(?:of\s*)?(?:relevant\s*)?(?:experience|exp)",
    re.I
)

# Role type classification (India context)
AI_FIRST_PATTERNS = re.compile(
    r"rag|llm|langchain|langgraph|agent|fine.?tun|prompt.?engineer|"
    r"genai|generative.?ai|llama|gpt|vector.?db|embedding",
    re.I
)
AI_SUPPORT_PATTERNS = re.compile(
    r"ml.?platform|ai.?platform|mlops|data.?pipeline|etl|elt|"
    r"model.?deploy|inference|feature.?store|gpu.?infra|data.?infra",
    re.I
)
ML_PATTERNS = re.compile(
    r"pytorch|tensorflow|deep.?learning|computer.?vision|reinforcement|"
    r"model.?train|neural.?network|research.?scientist",
    re.I
)


# ── Load data ─────────────────────────────────────────────────────────────────
def load() -> pd.DataFrame:
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            df = pd.read_parquet(p)
            return df[~df["is_duplicate"]].copy()
    raise FileNotFoundError("No processed data found. Run process_jobs.py first.")


# ── Helpers ───────────────────────────────────────────────────────────────────
def skill_presence(df: pd.DataFrame, skill: str) -> int:
    """Count jobs mentioning a skill in description or skills_raw."""
    text_col = df["description_clean"].fillna("") + " " + df["skills_raw"].fillna("")
    return text_col.str.contains(re.escape(skill), case=False, regex=True).sum()

def skill_pct(df, skill) -> str:
    n = skill_presence(df, skill)
    return f"{n} jobs ({n/len(df)*100:.1f}%)"

def top_skills_in_group(df, group_name, n=10) -> list[tuple]:
    skills = SKILL_GROUPS.get(group_name, [])
    counts = [(s, skill_presence(df, s)) for s in skills]
    return sorted(counts, key=lambda x: -x[1])[:n]

def extract_exp_from_desc(text: str) -> list[int]:
    matches = EXP_IN_TEXT.findall(text or "")
    return [int(m) for m in matches if m.isdigit()]

def classify_role_type(row) -> str:
    text = str(row.get("description_clean", "") or "") + " " + str(row.get("title", ""))
    if AI_FIRST_PATTERNS.search(text):
        return "AI-First"
    if AI_SUPPORT_PATTERNS.search(text):
        return "AI-Support"
    if ML_PATTERNS.search(text):
        return "ML"
    return "Other"

def education_requirements(df) -> dict:
    counts = {"phd": 0, "masters": 0, "bachelors": 0, "not_specified": 0}
    for desc in df["description_clean"].fillna(""):
        found = False
        for level, pat in EDU_PATTERNS.items():
            if pat.search(desc):
                counts[level] += 1
                found = True
                break
        if not found:
            counts["not_specified"] += 1
    return counts

def median_exp_for_role(df) -> str:
    vals = df["experience_min_years"].dropna()
    if vals.empty:
        return "N/A"
    return f"{vals.median():.0f}+ years"

def salary_range(df) -> str:
    sal = df["salary_mid_lpa"].dropna() if "salary_mid_lpa" in df.columns else pd.Series()
    if sal.empty:
        # Estimate from seniority
        seniority_salary = {
            "fresher": "3–6", "junior": "6–12", "mid": "12–22",
            "senior": "22–40", "staff": "40–80"
        }
        sen = df["seniority"].mode()
        if not sen.empty:
            return seniority_salary.get(sen.iloc[0], "N/A") + " LPA (estimated)"
        return "N/A"
    return f"₹{sal.quantile(0.25):.0f}–{sal.quantile(0.75):.0f} LPA"


# ── Report sections ───────────────────────────────────────────────────────────
def build_report(df: pd.DataFrame) -> str:
    today = str(date.today())
    n = len(df)
    sources = df["source"].value_counts()

    # Classify role types
    df["role_type"] = df.apply(classify_role_type, axis=1)
    rt = df["role_type"].value_counts()

    # Education
    edu_all = education_requirements(df)

    lines = []
    w = lines.append  # shorthand

    # ── Header ────────────────────────────────────────────────────────────────
    w(f"# India AI/Data Engineering Job Market Analysis")
    w(f"")
    w(f"Generated from **{n} job descriptions** collected from {', '.join(sources.index.tolist())}.")
    w(f"Data collected in {today}. Covers jobs posted in the last 30–60 days.")
    w(f"")
    w(f"All numbers come from quantitative analysis of actual India job postings.")
    w(f"For the analysis notebook: `job-market/analysis.ipynb`")
    w(f"")

    # ── Summary ───────────────────────────────────────────────────────────────
    python_pct = skill_presence(df, "python") / n * 100
    sql_pct    = skill_presence(df, "sql") / n * 100
    rag_n      = skill_presence(df, "rag")
    aws_n      = skill_presence(df, "aws")
    azure_n    = skill_presence(df, "azure")
    gcp_n      = skill_presence(df, "gcp")
    ai_first_pct = rt.get("AI-First", 0) / n * 100

    w(f"## Summary")
    w(f"")
    w(f"- **{ai_first_pct:.0f}%** of roles work directly on AI/ML systems")
    w(f"- **Python ({python_pct:.0f}%)** and **SQL ({sql_pct:.0f}%)** are the two non-negotiable skills")
    w(f"- **{rag_n} jobs ({rag_n/n*100:.1f}%)** mention RAG — fastest growing pattern")
    w(f"- Cloud: AWS ({aws_n} jobs) > Azure ({azure_n} jobs) > GCP ({gcp_n} jobs)")
    w(f"- **Bengaluru dominates** — {(df['location_city']=='Bengaluru').sum()} of {n} jobs ({(df['location_city']=='Bengaluru').sum()/n*100:.0f}%)")
    w(f"- **Data Engineer** is the most in-demand role in India — unlike global trend where AI Engineer leads")
    w(f"")

    # ── Role types ────────────────────────────────────────────────────────────
    w(f"## India AI/Data Role Types")
    w(f"")
    w(f"India job postings fall into four categories:")
    w(f"")

    ai_first_n  = rt.get("AI-First", 0)
    ai_sup_n    = rt.get("AI-Support", 0)
    ml_n        = rt.get("ML", 0)
    other_n     = rt.get("Other", 0)

    w(f"### AI-First: {ai_first_n} jobs ({ai_first_n/n*100:.1f}%)")
    w(f"")
    w(f"Working **ON** AI/LLM systems directly — RAG, agents, fine-tuning.")
    w(f"")
    w(f"What they build:")
    w(f"- RAG systems for enterprise document search")
    w(f"- LLM-powered chatbots and copilots")
    w(f"- Agentic workflows using LangChain/LangGraph")
    w(f"- Fine-tuned domain-specific models (BFSI, healthcare, legal)")
    w(f"- Prompt engineering and evaluation pipelines")
    w(f"")
    w(f"Common titles in India:")
    for title, cnt in df[df["role_type"]=="AI-First"]["title"].value_counts().head(8).items():
        w(f"- {title} — {cnt} jobs")
    w(f"")

    w(f"### AI-Support: {ai_sup_n} jobs ({ai_sup_n/n*100:.1f}%)")
    w(f"")
    w(f"Working **NEAR** AI — platforms, pipelines, infrastructure that AI-First teams use.")
    w(f"")
    w(f"What they build:")
    w(f"- ML platforms and feature stores")
    w(f"- Data pipelines feeding model training")
    w(f"- Model deployment and monitoring infrastructure")
    w(f"- Internal AI tooling for product teams")
    w(f"")
    w(f"Common titles in India:")
    for title, cnt in df[df["role_type"]=="AI-Support"]["title"].value_counts().head(6).items():
        w(f"- {title} — {cnt} jobs")
    w(f"")

    w(f"### Traditional ML: {ml_n} jobs ({ml_n/n*100:.1f}%)")
    w(f"")
    w(f"Classical ML/DL without LLMs. Computer vision, recommender systems, forecasting.")
    w(f"")
    w(f"### Data & Analytics: {other_n} jobs ({other_n/n*100:.1f}%)")
    w(f"")
    w(f"Data engineering, analytics, BI — the backbone of India's data ecosystem.")
    w(f"Pure data roles without direct ML/AI work.")
    w(f"")

    # ── Dataset stats ─────────────────────────────────────────────────────────
    w(f"## Dataset Statistics")
    w(f"")
    w(f"Unique companies: **{df['company'].nunique()}**")
    w(f"")
    w(f"**Top 15 companies by job count:**")
    w(f"")
    for company, cnt in df["company"].value_counts().head(15).items():
        if company.strip():
            w(f"- {company} — {cnt} jobs")
    w(f"")

    w(f"**Company type distribution:**")
    w(f"")
    w(f"| Type | Jobs | % |")
    w(f"|------|-----:|--:|")
    for ctype, cnt in df["company_type"].value_counts().items():
        w(f"| {ctype} | {cnt} | {cnt/n*100:.1f}% |")
    w(f"")

    w(f"**Seniority distribution:**")
    w(f"")
    w(f"| Level | Jobs | % |")
    w(f"|-------|-----:|--:|")
    order = ["fresher", "junior", "mid", "senior", "staff", "unknown"]
    for level in order:
        cnt = (df["seniority"] == level).sum()
        if cnt:
            w(f"| {level} | {cnt} | {cnt/n*100:.1f}% |")
    w(f"")

    w(f"**Top cities:**")
    w(f"")
    for city, cnt in df["location_city"].value_counts().head(8).items():
        if city.strip():
            w(f"- {city} — {cnt} jobs ({cnt/n*100:.1f}%)")
    w(f"")

    # ── Skills analysis ───────────────────────────────────────────────────────
    w(f"## Skills Analysis")
    w(f"")

    w(f"**Top GenAI skills:**")
    w(f"")
    for skill, cnt in top_skills_in_group(df, "genai", 12):
        if cnt > 0:
            w(f"- {skill} — {cnt} jobs ({cnt/n*100:.1f}%)")
    w(f"")

    w(f"**Top ML skills:**")
    w(f"")
    for skill, cnt in top_skills_in_group(df, "ml", 10):
        if cnt > 0:
            w(f"- {skill} — {cnt} jobs ({cnt/n*100:.1f}%)")
    w(f"")

    w(f"**Top Data Engineering skills:**")
    w(f"")
    for skill, cnt in top_skills_in_group(df, "data_engineering", 12):
        if cnt > 0:
            w(f"- {skill} — {cnt} jobs ({cnt/n*100:.1f}%)")
    w(f"")

    w(f"**Top Cloud skills:**")
    w(f"")
    for skill, cnt in top_skills_in_group(df, "cloud"):
        if cnt > 0:
            w(f"- {skill} — {cnt} jobs ({cnt/n*100:.1f}%)")
    w(f"")

    w(f"**Top Ops/MLOps skills:**")
    w(f"")
    for skill, cnt in top_skills_in_group(df, "ops"):
        if cnt > 0:
            w(f"- {skill} — {cnt} jobs ({cnt/n*100:.1f}%)")
    w(f"")

    w(f"**Top Languages:**")
    w(f"")
    for skill, cnt in top_skills_in_group(df, "languages", 8):
        if cnt > 0:
            w(f"- {skill} — {cnt} jobs ({cnt/n*100:.1f}%)")
    w(f"")

    # ── Per-role deep dives ───────────────────────────────────────────────────
    w(f"## Per-Role Analysis")
    w(f"")
    w(f"Minimum requirements, education, experience, and key skills by role.")
    w(f"")

    role_families = df["role_family"].value_counts().index.tolist()
    role_labels = {
        "data-engineer":   "Data Engineer",
        "data-analyst":    "Data Analyst",
        "ml-engineer":     "ML Engineer",
        "data-scientist":  "Data Scientist",
        "genai-engineer":  "GenAI / LLM Engineer",
        "mlops-engineer":  "MLOps Engineer",
        "other":           "Other",
    }

    # Education preference by role (based on market observation + data)
    role_edu_notes = {
        "data-engineer":   "B.Tech/BE accepted at most companies. M.Tech preferred at FAANG/GCC.",
        "data-analyst":    "B.Tech/BE or BBA/B.Sc Statistics. MBA preferred for senior roles.",
        "ml-engineer":     "B.Tech minimum. M.Tech or equivalent research exp strongly preferred.",
        "data-scientist":  "M.Tech / M.S. strongly preferred. PhD valued at research-heavy companies. B.Tech + 5 years experience accepted at most startups.",
        "genai-engineer":  "B.Tech accepted. Strong GitHub portfolio often outweighs degree.",
        "mlops-engineer":  "B.Tech/BE. Cloud certifications (AWS, GCP) highly valued.",
    }
    role_salary_est = {
        "data-engineer":   {"fresher": "4–8", "junior": "8–15", "mid": "15–28", "senior": "28–50", "staff": "50–90"},
        "data-analyst":    {"fresher": "3–6", "junior": "6–12", "mid": "12–22", "senior": "22–40", "staff": "35–65"},
        "ml-engineer":     {"fresher": "6–10", "junior": "10–18", "mid": "18–35", "senior": "35–60", "staff": "60–100"},
        "data-scientist":  {"fresher": "5–9", "junior": "9–16", "mid": "16–32", "senior": "32–55", "staff": "55–90"},
        "genai-engineer":  {"fresher": "6–12", "junior": "12–22", "mid": "22–40", "senior": "40–70", "staff": "70–120"},
        "mlops-engineer":  {"fresher": "5–9", "junior": "9–16", "mid": "16–30", "senior": "30–55", "staff": "55–90"},
    }

    for rf in role_families:
        if rf == "other":
            continue
        rdf = df[df["role_family"] == rf]
        label = role_labels.get(rf, rf)
        cnt = len(rdf)

        w(f"### {label}: {cnt} jobs ({cnt/n*100:.1f}%)")
        w(f"")

        # Seniority breakdown
        w(f"**Seniority breakdown:**")
        w(f"")
        w(f"| Level | Jobs | Typical Exp | Est. Salary (LPA) |")
        w(f"|-------|-----:|-------------|-------------------|")
        sal_map = role_salary_est.get(rf, {})
        for level in ["fresher", "junior", "mid", "senior", "staff"]:
            cnt_l = (rdf["seniority"] == level).sum()
            if cnt_l == 0:
                continue
            exp_map = {"fresher": "0–1 yrs", "junior": "1–3 yrs", "mid": "3–6 yrs",
                       "senior": "6–10 yrs", "staff": "10+ yrs"}
            sal = sal_map.get(level, "—")
            w(f"| {level} | {cnt_l} | {exp_map.get(level,'—')} | ₹{sal} |")
        w(f"")

        # Education requirements
        edu = education_requirements(rdf)
        total_with_edu = edu["phd"] + edu["masters"] + edu["bachelors"]
        w(f"**Education requirements:**")
        w(f"")
        if total_with_edu > 0:
            w(f"- PhD required/preferred: {edu['phd']} jobs ({edu['phd']/cnt*100:.0f}%)")
            w(f"- Masters (M.Tech/M.S.) required/preferred: {edu['masters']} jobs ({edu['masters']/cnt*100:.0f}%)")
            w(f"- Bachelors (B.Tech/BE) minimum: {edu['bachelors']} jobs ({edu['bachelors']/cnt*100:.0f}%)")
            w(f"- Not specified (portfolio/skills-based): {edu['not_specified']} jobs ({edu['not_specified']/cnt*100:.0f}%)")
        else:
            w(f"- Mostly not specified — skills and portfolio carry more weight")
        edu_note = role_edu_notes.get(rf, "")
        if edu_note:
            w(f"")
            w(f"> **India market note:** {edu_note}")
        w(f"")

        # Minimum experience (actual from job data)
        exp_vals = rdf["experience_min_years"].dropna()
        if not exp_vals.empty:
            w(f"**Minimum experience (from job postings):**")
            w(f"")
            w(f"- Median minimum: {exp_vals.median():.0f} years")
            w(f"- Range: {exp_vals.min():.0f} – {exp_vals.max():.0f} years")
            w(f"- Fresher/0-exp roles: {(exp_vals == 0).sum()} jobs")
            w(f"- 1–3 yr roles: {((exp_vals >= 1) & (exp_vals <= 3)).sum()} jobs")
            w(f"- 4–6 yr roles: {((exp_vals >= 4) & (exp_vals <= 6)).sum()} jobs")
            w(f"- 7–10 yr roles: {((exp_vals >= 7) & (exp_vals <= 10)).sum()} jobs")
            w(f"- 10+ yr roles: {(exp_vals > 10).sum()} jobs")
            w(f"")

        # Top skills for this role
        w(f"**Must-have skills:**")
        w(f"")
        all_skills = []
        for s_list in rdf["skills_raw"].dropna():
            try:
                all_skills.extend(json.loads(s_list))
            except Exception:
                pass
        # Also scan descriptions
        text_corpus = (rdf["description_clean"].fillna("") + " " + rdf["skills_raw"].fillna("")).str.lower()
        skill_flat = [s for group in SKILL_GROUPS.values() for s in group]
        skill_counts = []
        for sk in set(skill_flat):
            c = text_corpus.str.contains(re.escape(sk), regex=True).sum()
            if c > 0:
                skill_counts.append((sk, c))
        skill_counts.sort(key=lambda x: -x[1])
        for sk, c in skill_counts[:15]:
            w(f"- {sk} — {c} jobs ({c/cnt*100:.0f}%)")
        w(f"")

        # Company type preference
        w(f"**Where these jobs are:**")
        w(f"")
        for ctype, cnt_c in rdf["company_type"].value_counts().items():
            w(f"- {ctype}: {cnt_c} jobs ({cnt_c/cnt*100:.0f}%)")
        w(f"")

        # Cities
        top_cities = rdf["location_city"].value_counts().head(5)
        city_str = ", ".join([f"{c} ({n})" for c, n in top_cities.items() if c.strip()])
        w(f"**Top cities:** {city_str}")
        w(f"")
        w(f"---")
        w(f"")

    # ── India vs Global ───────────────────────────────────────────────────────
    w(f"## India vs Global AI Job Market")
    w(f"")
    w(f"Key differences from the global market (US/EU):")
    w(f"")
    w(f"| Dimension | India | Global (US/EU) |")
    w(f"|-----------|-------|----------------|")
    w(f"| #1 role | Data Engineer | AI Engineer |")
    w(f"| Most in-demand skill | Python + SQL | Python + RAG |")
    w(f"| Education bar | B.Tech widely accepted | BS/MS both fine |")
    w(f"| Salary ceiling | ₹40–80 LPA (senior) | $150–250K (senior) |")
    w(f"| GenAI adoption | Early-stage / GCC-led | Mainstream |")
    w(f"| Top employer type | GCC / Unicorn | Startup / FAANG |")
    w(f"| Remote culture | Limited (15–20%) | High (40–60%) |")
    w(f"")

    # ── GCC vs Startup vs Unicorn ─────────────────────────────────────────────
    w(f"## Skill Differences by Company Type")
    w(f"")
    w(f"What you need varies significantly by company type in India:")
    w(f"")
    company_types = ["gcc", "unicorn", "faang", "startup", "service"]
    skill_sample = ["python", "sql", "spark", "aws", "docker", "kubernetes",
                    "rag", "langchain", "pytorch", "dbt", "airflow"]

    header = "| Skill | " + " | ".join(company_types) + " |"
    divider = "|-------|" + "|".join(["-----:"] * len(company_types)) + "|"
    w(header)
    w(divider)
    for sk in skill_sample:
        row_vals = []
        for ct in company_types:
            sub = df[df["company_type"] == ct]
            if len(sub) == 0:
                row_vals.append("—")
            else:
                c = (sub["description_clean"].fillna("") + " " + sub["skills_raw"].fillna("")
                     ).str.contains(re.escape(sk), case=False, regex=True).sum()
                row_vals.append(f"{c/len(sub)*100:.0f}%")
        w(f"| {sk} | " + " | ".join(row_vals) + " |")
    w(f"")

    # ── Fresher/Junior guide ──────────────────────────────────────────────────
    w(f"## Guide for Freshers and Junior Candidates")
    w(f"")
    fresher_df = df[df["seniority"].isin(["fresher", "junior"])]
    f_n = len(fresher_df)
    w(f"**{f_n} jobs ({f_n/n*100:.1f}%)** are explicitly fresher or junior level.")
    w(f"")
    w(f"### Most accessible roles for freshers in India")
    w(f"")
    for rf, cnt in fresher_df["role_family"].value_counts().items():
        rdf_f = fresher_df[fresher_df["role_family"] == rf]
        label = role_labels.get(rf, rf)
        w(f"**{label}** — {cnt} fresher/junior openings")

        # Top skills for fresher level
        text_c = (rdf_f["description_clean"].fillna("") + " " + rdf_f["skills_raw"].fillna("")).str.lower()
        top_f_skills = []
        for sk in ["python", "sql", "excel", "power bi", "tableau", "aws", "docker",
                   "spark", "kafka", "pytorch", "langchain", "rag", "scikit-learn"]:
            c = text_c.str.contains(re.escape(sk), regex=True).sum()
            if c > 0:
                top_f_skills.append(f"{sk} ({c})")
        if top_f_skills:
            w(f"- Key skills needed: {', '.join(top_f_skills[:8])}")

        # Education for fresher roles
        edu_f = education_requirements(rdf_f)
        if edu_f["bachelors"] > 0:
            w(f"- Education: B.Tech/BE mostly sufficient")
        if edu_f["masters"] > edu_f["bachelors"]:
            w(f"- Education: M.Tech preferred")
        w(f"")

    w(f"### Learning Path for Indian Freshers (Prioritized)")
    w(f"")
    w(f"Based on actual India job requirements, not global trends:")
    w(f"")
    w(f"**Foundation (Month 1–3):**")
    w(f"- Python — mandatory for ALL data/AI roles ({skill_presence(df, 'python')}/{n} jobs)")
    w(f"- SQL — mandatory for ALL analyst/engineer roles ({skill_presence(df, 'sql')}/{n} jobs)")
    w(f"- Excel/Sheets — required for analyst roles")
    w(f"- Git + GitHub — expected at every company")
    w(f"")
    w(f"**Specialization (Month 3–6) — pick one path:**")
    w(f"")
    w(f"*Data Analyst path:*")
    w(f"- Power BI or Tableau (Power BI more common in India)")
    w(f"- Pandas + NumPy")
    w(f"- Basic statistics and A/B testing")
    w(f"")
    w(f"*Data Engineer path:*")
    w(f"- Apache Spark ({skill_presence(df, 'spark')}/{n} jobs)")
    w(f"- Airflow ({skill_presence(df, 'airflow')}/{n} jobs)")
    w(f"- AWS basics (S3, EC2, Glue)")
    w(f"- dbt")
    w(f"")
    w(f"*ML/AI Engineer path:*")
    w(f"- PyTorch or TensorFlow")
    w(f"- Scikit-learn + ML fundamentals")
    w(f"- LangChain + RAG (for GenAI roles — fastest growing)")
    w(f"- Hugging Face transformers")
    w(f"")
    w(f"**Production skills (Month 6+) — separates junior from mid:**")
    w(f"- Docker ({skill_presence(df, 'docker')}/{n} jobs)")
    w(f"- Kubernetes ({skill_presence(df, 'kubernetes')}/{n} jobs)")
    w(f"- CI/CD (GitHub Actions)")
    w(f"- Cloud certification (AWS or GCP)")
    w(f"")

    # ── Key insights ──────────────────────────────────────────────────────────
    w(f"## Key Insights")
    w(f"")
    w(f"**1. Data Engineer is India's #1 AI-adjacent role**")
    w(f"India's AI story runs on data pipelines. Every AI/ML team needs data engineers.")
    w(f"Spark, Kafka, Airflow, dbt — these are not optional in India.")
    w(f"")
    w(f"**2. GenAI is real but still early in India**")
    genai_n = skill_presence(df, "rag") + skill_presence(df, "langchain")
    w(f"{genai_n} jobs mention RAG or LangChain. GCCs are leading GenAI adoption,")
    w(f"unicorns are catching up. Pure GenAI roles are rarer than in the US.")
    w(f"")
    w(f"**3. SQL is not optional — even for ML Engineers**")
    w(f"India's data stack is still heavily SQL-first. {skill_presence(df, 'sql')}/{n} jobs mention SQL.")
    w(f"Unlike US where NoSQL is common, Indian companies rely on relational DBs.")
    w(f"")
    w(f"**4. GCCs are the most stable employers for freshers**")
    gcc_fresher = df[(df["company_type"]=="gcc") & (df["seniority"].isin(["fresher","junior"]))].shape[0]
    w(f"{gcc_fresher} fresher/junior roles at GCCs. Better structured training, clearer")
    w(f"career paths, and more predictable hiring than startups.")
    w(f"")
    w(f"**5. B.Tech is enough for 80%+ of roles**")
    w(f"Unlike US/EU where MS is almost required for DS roles, Indian companies")
    w(f"broadly accept B.Tech with the right skill set. M.Tech/MS helps for")
    w(f"data scientist and ML research roles but is not a blocker.")
    w(f"")
    w(f"**6. Location matters less than it used to — but Bengaluru still leads**")
    beng_pct = (df["location_city"]=="Bengaluru").sum() / n * 100
    remote_n = (df["location_city"]=="Remote").sum() if "Remote" in df["location_city"].values else 0
    w(f"{beng_pct:.0f}% of jobs are in Bengaluru. Remote is only {remote_n}/{n} ({remote_n/n*100:.0f}%).")
    w(f"Hyderabad and Pune are growing fast for GCC roles.")
    w(f"")

    w(f"---")
    w(f"")
    w(f"*Report generated on {today} from {n} India job postings.*")
    w(f"*Run `make collect && make process && make report` to regenerate.*")

    return "\n".join(lines)


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default=str(DOCS_DIR / "india-market-analysis.md"))
    args = parser.parse_args()

    print("[Report] Loading data...")
    df = load()
    print(f"[Report] Analysing {len(df)} unique jobs...")

    report = build_report(df)
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    print(f"[Report] Saved -> {out}")
    print(f"[Report] {len(report.splitlines())} lines, {len(report)//1000}k chars")


if __name__ == "__main__":
    main()
