# setup_repo.ps1
# Run this from inside your project folder:
# PS> .\setup_repo.ps1

Write-Host "Setting up ai-engineering-field-guide-india..." -ForegroundColor Cyan

# ── Create all directories ────────────────────────────────────────────────────
$dirs = @(
    "data\raw",
    "data\processed",
    "job-market\src\collect",
    "job-market\src\process",
    "job-market\src\analyze",
    "job-market\app",
    "job-market\notebooks",
    "job-market\reports",
    "roles",
    "interviews",
    "projects",
    "docs",
    "images"
)
foreach ($dir in $dirs) {
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
    Write-Host "  [OK] $dir" -ForegroundColor Green
}

# ── job_schema.py ─────────────────────────────────────────────────────────────
@'
"""
job_schema.py - Canonical Python dataclass for a job record.
"""
from dataclasses import dataclass, field, asdict
from typing import Optional
import hashlib, json

@dataclass
class Job:
    source: str
    source_url: str
    date_scraped: str
    date_posted: Optional[str] = None
    company: str = ""
    company_type: str = "unknown"
    title: str = ""
    title_normalized: str = ""
    role_family: str = "other"
    seniority: str = "unknown"
    location: str = ""
    location_city: str = ""
    location_state: str = ""
    location_type: str = "unknown"
    metro: bool = False
    employment_type: str = "full-time"
    experience_raw: Optional[str] = None
    experience_min_years: Optional[int] = None
    experience_max_years: Optional[int] = None
    salary_raw: Optional[str] = None
    salary_min_lpa: Optional[float] = None
    salary_max_lpa: Optional[float] = None
    description_raw: str = ""
    description_clean: str = ""
    skills_raw: list = field(default_factory=list)
    skills_extracted: list = field(default_factory=list)
    responsibilities: Optional[list] = None
    requirements: Optional[list] = None
    is_duplicate: bool = False
    duplicate_of: Optional[str] = None
    job_id: str = ""

    def __post_init__(self):
        if not self.job_id:
            raw = f"{self.source}|{self.source_url}|{self.date_scraped}"
            self.job_id = hashlib.md5(raw.encode()).hexdigest()[:8]

    def to_dict(self): return asdict(self)
    def to_json(self): return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
'@ | Set-Content -Path "job-market\src\job_schema.py" -Encoding UTF8
Write-Host "  [OK] job-market\src\job_schema.py" -ForegroundColor Green

# ── collect_wellfound.py ──────────────────────────────────────────────────────
@'
"""
collect_wellfound.py
Collects AI/ML/Data engineering job postings from Wellfound.

Usage:
    python job-market/src/collect/collect_wellfound.py --query "data engineer" --location India --max 10
"""
import argparse, json, time, re
from datetime import date
from pathlib import Path
import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

REPO_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = REPO_ROOT / "data" / "raw" / "wellfound"
RAW_DIR.mkdir(parents=True, exist_ok=True)

SEARCH_URL = "https://wellfound.com/jobs"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
DELAY = 2.0

@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=10))
def get_page(url, params=None):
    resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
    resp.raise_for_status()
    return resp

def parse_card(card, date_scraped):
    job = {
        "source": "wellfound", "source_url": "", "date_scraped": date_scraped,
        "date_posted": None, "company": "", "title": "", "location": "",
        "location_type": "unknown", "salary_raw": None, "skills_raw": [], "description_raw": "",
    }
    title_tag = card.select_one("a[data-test='JobListingTitle']") or card.select_one("h2 a")
    if title_tag:
        job["title"] = title_tag.get_text(strip=True)
        href = title_tag.get("href", "")
        job["source_url"] = ("https://wellfound.com" + href) if href.startswith("/") else href
    company_tag = card.select_one("[data-test='StartupResult'] a") or card.select_one(".company-name")
    if company_tag:
        job["company"] = company_tag.get_text(strip=True)
    loc_tags = card.select("[data-test='JobListing__Location'], .location")
    if loc_tags:
        job["location"] = " | ".join(t.get_text(strip=True) for t in loc_tags)
        loc = job["location"].lower()
        job["location_type"] = "remote" if "remote" in loc else "hybrid" if "hybrid" in loc else "onsite"
    salary_tag = card.select_one("[data-test='JobListing__Compensation']")
    if salary_tag:
        job["salary_raw"] = salary_tag.get_text(strip=True)
    skill_tags = card.select(".tag, [data-test='JobListing__Tags'] span")
    job["skills_raw"] = [t.get_text(strip=True) for t in skill_tags if t.get_text(strip=True)]
    return job

def collect(query, location="India", max_jobs=200):
    jobs = []
    date_scraped = str(date.today())
    page = 1
    print(f"[Wellfound] Collecting '{query}' in '{location}' (max {max_jobs})")
    while len(jobs) < max_jobs:
        try:
            time.sleep(DELAY)
            resp = get_page(SEARCH_URL, params={"q": query, "location": location, "page": page})
            soup = BeautifulSoup(resp.text, "lxml")
        except Exception as e:
            print(f"  [ERROR] Page {page}: {e}")
            break
        cards = soup.select("[data-test='JobListings'] li, .job-listing")
        if not cards:
            print(f"  [INFO] No cards on page {page}. Stopping.")
            break
        for card in cards:
            if len(jobs) >= max_jobs:
                break
            job = parse_card(card, date_scraped)
            if job["title"]:
                jobs.append(job)
                print(f"  [{len(jobs):03d}] {job['company']} -- {job['title']}")
        page += 1
    print(f"[Wellfound] Collected {len(jobs)} jobs.")
    return jobs

def write_jsonl(jobs, query):
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"wellfound_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Wellfound] Wrote {len(jobs)} records -> {out}")
    return out

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="machine learning engineer")
    parser.add_argument("--location", default="India")
    parser.add_argument("--max", type=int, default=200)
    args = parser.parse_args()
    jobs = collect(args.query, args.location, args.max)
    if jobs:
        write_jsonl(jobs, args.query)
    else:
        print("[WARN] No jobs collected. Wellfound may require Playwright for JS rendering.")

if __name__ == "__main__":
    main()
'@ | Set-Content -Path "job-market\src\collect\collect_wellfound.py" -Encoding UTF8
Write-Host "  [OK] job-market\src\collect\collect_wellfound.py" -ForegroundColor Green

# ── process_jobs.py ───────────────────────────────────────────────────────────
@'
"""
process_jobs.py - Clean, normalize, deduplicate raw job data.
Usage: python job-market/src/process/process_jobs.py
"""
import argparse, hashlib, json, re
from pathlib import Path
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

CITY_ALIASES = {
    "bangalore": "Bengaluru", "bengaluru": "Bengaluru", "blr": "Bengaluru",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad", "pune": "Pune",
    "delhi": "Delhi NCR", "new delhi": "Delhi NCR", "ncr": "Delhi NCR",
    "gurgaon": "Delhi NCR", "gurugram": "Delhi NCR", "noida": "Delhi NCR",
    "mumbai": "Mumbai", "bombay": "Mumbai", "chennai": "Chennai", "madras": "Chennai",
    "kolkata": "Kolkata", "kochi": "Kochi", "cochin": "Kochi",
}
METRO_CITIES = {"Bengaluru", "Hyderabad", "Pune", "Delhi NCR", "Mumbai", "Chennai"}
STATE_MAP = {
    "Bengaluru": "Karnataka", "Hyderabad": "Telangana", "Pune": "Maharashtra",
    "Delhi NCR": "Delhi/NCR", "Mumbai": "Maharashtra", "Chennai": "Tamil Nadu",
}
COMPANY_TYPES = {
    "google": "faang", "amazon": "faang", "microsoft": "faang", "meta": "faang",
    "flipkart": "unicorn", "swiggy": "unicorn", "razorpay": "unicorn",
    "phonepe": "unicorn", "cred": "unicorn", "zepto": "unicorn",
    "krutrim": "startup", "sarvam": "startup",
    "tcs": "service", "infosys": "service", "wipro": "service", "hcl": "service",
    "accenture": "gcc", "jpmorgan": "gcc", "goldman sachs": "gcc",
}
ROLE_PATTERNS = [
    ("genai-engineer",  r"genai|llm|generative ai|large language|langchain|rag"),
    ("mlops-engineer",  r"mlops|ml platform|ml infrastructure"),
    ("data-engineer",   r"data engineer|etl engineer|analytics engineer|pipeline engineer"),
    ("data-analyst",    r"data analyst|business analyst|bi analyst|bi engineer"),
    ("data-scientist",  r"data scientist|applied scientist|research scientist"),
    ("ml-engineer",     r"machine learning|ml engineer|ai engineer|deep learning"),
]
FLUFF = re.compile(r"\b(urgent|opening|vacancy|opportunity|role|position|immediate|hiring)\b", re.IGNORECASE)
HTML_TAG = re.compile(r"<[^>]+>")
EXP_RANGE = re.compile(r"(\d+)\s*[-to]+\s*(\d+)\s*(?:years?|yrs?)", re.IGNORECASE)
EXP_SINGLE = re.compile(r"(\d+)\+?\s*(?:years?|yrs?)", re.IGNORECASE)

def normalize_location(raw):
    if not raw: return "", "", "unknown", False
    text = raw.lower()
    loc_type = "remote" if "remote" in text else "hybrid" if "hybrid" in text else "onsite"
    city = next((v for k, v in CITY_ALIASES.items() if k in text), "")
    return city, STATE_MAP.get(city, ""), loc_type, city in METRO_CITIES

def classify_role(title):
    t = title.lower()
    for family, pattern in ROLE_PATTERNS:
        if re.search(pattern, t): return family
    return "other"

def classify_seniority(title, exp_raw=""):
    text = (title + " " + (exp_raw or "")).lower()
    if re.search(r"staff|principal|distinguished", text): return "staff"
    if re.search(r"\bsenior\b|sr\.|lead\b", text): return "senior"
    if re.search(r"\bjunior\b|jr\.|associate\b", text): return "junior"
    if re.search(r"fresher|graduate|intern|0-1|entry", text): return "fresher"
    return "mid"

def classify_company(company):
    c = company.lower()
    return next((v for k, v in COMPANY_TYPES.items() if k in c), "other")

def parse_exp(raw):
    if not raw: return None, None
    m = EXP_RANGE.search(raw)
    if m: return int(m.group(1)), int(m.group(2))
    m = EXP_SINGLE.search(raw)
    if m: v = int(m.group(1)); return v, v + 3
    return None, None

def make_id(source, url, date_scraped):
    return hashlib.md5(f"{source}|{url}|{date_scraped}".encode()).hexdigest()[:8]

def load_raw(raw_dir):
    records = []
    files = list(Path(raw_dir).rglob("*.jsonl"))
    print(f"[Process] Found {len(files)} JSONL files")
    for f in files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try: records.append(json.loads(line))
                    except: pass
    print(f"[Process] Loaded {len(records)} raw records")
    return records

def deduplicate(df):
    df = df.sort_values("date_scraped")
    key = df["company"].str.lower() + "|" + df["title_normalized"] + "|" + df["location_city"].str.lower()
    seen, is_dupe, dupe_of = {}, [], []
    for k, jid in zip(key, df["job_id"]):
        if k in seen: is_dupe.append(True); dupe_of.append(seen[k])
        else: seen[k] = jid; is_dupe.append(False); dupe_of.append(None)
    df["is_duplicate"] = is_dupe
    df["duplicate_of"] = dupe_of
    return df

def process(records):
    rows = []
    for r in records:
        city, state, loc_type, metro = normalize_location(r.get("location", ""))
        exp_min, exp_max = parse_exp(r.get("experience_raw", ""))
        title = r.get("title", "").strip()
        title_norm = FLUFF.sub("", title.lower()).strip()
        desc_clean = HTML_TAG.sub(" ", r.get("description_raw", ""))
        rows.append({
            "job_id": make_id(r.get("source",""), r.get("source_url",""), r.get("date_scraped","")),
            "source": r.get("source", ""), "source_url": r.get("source_url", ""),
            "date_scraped": r.get("date_scraped", ""), "date_posted": r.get("date_posted"),
            "company": r.get("company", "").strip(),
            "company_type": classify_company(r.get("company", "")),
            "title": title, "title_normalized": title_norm,
            "role_family": classify_role(title),
            "seniority": classify_seniority(title, r.get("experience_raw", "")),
            "location": r.get("location", ""), "location_city": city,
            "location_state": state, "location_type": loc_type, "metro": metro,
            "employment_type": r.get("employment_type", "full-time"),
            "experience_raw": r.get("experience_raw"),
            "experience_min_years": exp_min, "experience_max_years": exp_max,
            "salary_raw": r.get("salary_raw"),
            "description_clean": desc_clean,
            "description_raw": r.get("description_raw", ""),
            "skills_raw": json.dumps(r.get("skills_raw", [])),
            "skills_extracted": json.dumps([]),
            "is_duplicate": False, "duplicate_of": None,
        })
    df = pd.DataFrame(rows)
    df = deduplicate(df)
    print(f"[Process] {len(df)} total, {df['is_duplicate'].sum()} duplicates")
    return df

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(RAW_DIR))
    parser.add_argument("--output", default=str(PROCESSED_DIR / "jobs.parquet"))
    args = parser.parse_args()
    records = load_raw(args.input)
    if not records:
        print("[WARN] No raw data found. Run collector first.")
        return
    df = process(records)
    df.to_parquet(args.output, index=False)
    df.to_csv(args.output.replace(".parquet", ".csv"), index=False)
    print(f"[Process] Saved -> {args.output}")
    print(f"\nBy role:\n{df[~df['is_duplicate']]['role_family'].value_counts().to_string()}")
    print(f"\nBy city:\n{df[~df['is_duplicate']]['location_city'].value_counts().head(8).to_string()}")

if __name__ == "__main__":
    main()
'@ | Set-Content -Path "job-market\src\process\process_jobs.py" -Encoding UTF8
Write-Host "  [OK] job-market\src\process\process_jobs.py" -ForegroundColor Green

# ── skills_baseline.py ────────────────────────────────────────────────────────
@'
"""
skills_baseline.py - Keyword-based skill extraction.
Usage: python job-market/src/analyze/skills_baseline.py
"""
import argparse, json, re
from pathlib import Path
from collections import Counter
import pandas as pd
from tqdm import tqdm

REPO_ROOT = Path(__file__).resolve().parents[4]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"

SKILLS = {
    "Python": [r"\bpython\b"], "SQL": [r"\bsql\b"],
    "Java": [r"\bjava\b(?!script)"], "Scala": [r"\bscala\b"],
    "Go": [r"\bgolang\b"], "R": [r"\brlang\b"],
    "PyTorch": [r"\bpytorch\b"], "TensorFlow": [r"\btensorflow\b"],
    "scikit-learn": [r"\bscikit.learn\b", r"\bsklearn\b"],
    "XGBoost": [r"\bxgboost\b"], "LightGBM": [r"\blightgbm\b"],
    "Hugging Face": [r"\bhugging.?face\b", r"\btransformers\b"],
    "LangChain": [r"\blangchain\b"], "LlamaIndex": [r"\bllama.?index\b"],
    "OpenAI API": [r"\bopenai\b"], "RAG": [r"\brag\b", r"\bretrieval.?augmented\b"],
    "Vector DB": [r"\bpinecone\b", r"\bweaviate\b", r"\bchroma\b", r"\bpgvector\b"],
    "Fine-tuning LLMs": [r"\bpeft\b", r"\blora\b", r"\bqlora\b"],
    "Docker": [r"\bdocker\b"], "Kubernetes": [r"\bkubernetes\b", r"\bk8s\b"],
    "MLflow": [r"\bmlflow\b"], "Kubeflow": [r"\bkubeflow\b"],
    "Airflow": [r"\bairflow\b"], "Weights & Biases": [r"\bwandb\b"],
    "Apache Spark": [r"\bspark\b", r"\bpyspark\b"], "Kafka": [r"\bkafka\b"],
    "Flink": [r"\bflink\b"], "dbt": [r"\bdbt\b"],
    "Databricks": [r"\bdatabricks\b"], "Snowflake": [r"\bsnowflake\b"],
    "BigQuery": [r"\bbigquery\b"], "Redshift": [r"\bredshift\b"],
    "Pandas": [r"\bpandas\b"], "NumPy": [r"\bnumpy\b"],
    "Tableau": [r"\btableau\b"], "Power BI": [r"\bpower.?bi\b"],
    "Looker": [r"\blooker\b"],
    "AWS": [r"\baws\b"], "GCP": [r"\bgcp\b", r"\bgoogle cloud\b"],
    "Azure": [r"\bazure\b"], "Vertex AI": [r"\bvertex.?ai\b"],
    "SageMaker": [r"\bsagemaker\b"],
    "PostgreSQL": [r"\bpostgresql\b", r"\bpostgres\b"],
    "MongoDB": [r"\bmongodb\b"], "Redis": [r"\bredis\b"],
    "FastAPI": [r"\bfastapi\b"], "Flask": [r"\bflask\b"],
    "Terraform": [r"\bterraform\b"], "Prometheus": [r"\bprometheus\b"],
    "Grafana": [r"\bgrafana\b"], "Streamlit": [r"\bstreamlit\b"],
    "CI/CD": [r"\bci.?cd\b", r"\bgithub actions\b", r"\bjenkins\b"],
}
COMPILED = {skill: re.compile("|".join(p), re.IGNORECASE) for skill, p in SKILLS.items()}

def extract_skills(text):
    return [s for s, pat in COMPILED.items() if pat.search(str(text))]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(PROCESSED_DIR / "jobs.parquet"))
    args = parser.parse_args()
    path = Path(args.input)
    if not path.exists():
        print(f"[ERROR] File not found: {path}. Run process_jobs.py first.")
        return
    print(f"[Skills] Reading {path}")
    df = pd.read_parquet(path)
    tqdm.pandas(desc="Extracting skills")
    df["skills_extracted"] = df["description_clean"].progress_apply(
        lambda t: json.dumps(extract_skills(t))
    )
    out = path.parent / "jobs_with_skills.parquet"
    df.to_parquet(out, index=False)
    df.to_csv(out.with_suffix(".csv"), index=False)
    print(f"[Skills] Saved -> {out}")
    all_skills = []
    for s in df[~df["is_duplicate"]]["skills_extracted"]:
        all_skills.extend(json.loads(s))
    top = Counter(all_skills).most_common(20)
    print("\n-- Top 20 Skills --")
    for skill, count in top:
        bar = "█" * (count * 25 // (top[0][1] + 1))
        print(f"  {skill:<22} {bar} {count}")

if __name__ == "__main__":
    main()
'@ | Set-Content -Path "job-market\src\analyze\skills_baseline.py" -Encoding UTF8
Write-Host "  [OK] job-market\src\analyze\skills_baseline.py" -ForegroundColor Green

# ── streamlit_app.py ──────────────────────────────────────────────────────────
@'
"""
streamlit_app.py - Dashboard for India AI/Data job market.
Usage: streamlit run job-market/app/streamlit_app.py
"""
import json
from pathlib import Path
from collections import Counter
import pandas as pd
import plotly.express as px
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = REPO_ROOT / "data" / "processed" / "jobs_with_skills.parquet"
FALLBACK   = REPO_ROOT / "data" / "processed" / "jobs.parquet"

st.set_page_config(page_title="India AI/Data Job Market", page_icon="IN", layout="wide")

@st.cache_data
def load_data():
    path = DATA_PATH if DATA_PATH.exists() else (FALLBACK if FALLBACK.exists() else None)
    if not path:
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df = df[~df["is_duplicate"]].copy()
    df["skills_list"] = df["skills_extracted"].apply(
        lambda x: json.loads(x) if isinstance(x, str) else []
    )
    return df

df = load_data()

st.title("India AI/Data Engineering Job Market")

if df.empty:
    st.error("No data yet. Run the pipeline first:")
    st.code("python job-market/src/collect/collect_wellfound.py --query \"data engineer\" --location India --max 50\npython job-market/src/process/process_jobs.py\npython job-market/src/analyze/skills_baseline.py")
    st.stop()

# Sidebar
st.sidebar.title("Filters")
roles = st.sidebar.multiselect("Role Family", sorted(df["role_family"].unique()), default=list(df["role_family"].unique()))
cities = st.sidebar.multiselect("City", sorted(df["location_city"].dropna().unique()))
seniority = st.sidebar.multiselect("Seniority", ["fresher","junior","mid","senior","staff","unknown"], default=["fresher","junior","mid","senior","staff","unknown"])

filtered = df[df["role_family"].isin(roles) & df["seniority"].isin(seniority)]
if cities:
    filtered = filtered[filtered["location_city"].isin(cities)]

# KPIs
c1,c2,c3,c4 = st.columns(4)
c1.metric("Total Jobs", f"{len(filtered):,}")
c2.metric("Companies", f"{filtered['company'].nunique():,}")
c3.metric("Cities", f"{filtered['location_city'].nunique():,}")
c4.metric("Roles", f"{filtered['role_family'].nunique():,}")
st.divider()

# Charts
col1, col2 = st.columns(2)
with col1:
    all_skills = []
    for s in filtered["skills_list"]: all_skills.extend(s)
    if all_skills:
        top = Counter(all_skills).most_common(20)
        sdf = pd.DataFrame(top, columns=["Skill","Count"])
        fig = px.bar(sdf, x="Count", y="Skill", orientation="h", title="Top 20 Skills", color="Count", color_continuous_scale="blues")
        fig.update_layout(yaxis={"categoryorder":"total ascending"}, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

with col2:
    counts = filtered["role_family"].value_counts().reset_index()
    counts.columns = ["role","count"]
    fig2 = px.pie(counts, names="role", values="count", title="Jobs by Role", hole=0.4)
    st.plotly_chart(fig2, use_container_width=True)

col3, col4 = st.columns(2)
with col3:
    city_counts = filtered["location_city"].value_counts().reset_index().head(8)
    city_counts.columns = ["city","count"]
    fig3 = px.bar(city_counts[city_counts["city"].str.strip()!=""], x="city", y="count", title="Jobs by City", color="count", color_continuous_scale="purples")
    st.plotly_chart(fig3, use_container_width=True)

with col4:
    sen_counts = filtered["seniority"].value_counts().reset_index()
    sen_counts.columns = ["seniority","count"]
    fig4 = px.bar(sen_counts, x="seniority", y="count", title="Jobs by Seniority", color="count", color_continuous_scale="oranges")
    st.plotly_chart(fig4, use_container_width=True)

st.divider()
st.subheader("Job Listings")
show_cols = [c for c in ["company","title","role_family","seniority","location_city","company_type","date_scraped"] if c in filtered.columns]
st.dataframe(filtered[show_cols].reset_index(drop=True), use_container_width=True)
'@ | Set-Content -Path "job-market\app\streamlit_app.py" -Encoding UTF8
Write-Host "  [OK] job-market\app\streamlit_app.py" -ForegroundColor Green

# ── __init__.py files ─────────────────────────────────────────────────────────
"" | Set-Content "job-market\src\__init__.py"
"" | Set-Content "job-market\src\collect\__init__.py"
"" | Set-Content "job-market\src\process\__init__.py"
"" | Set-Content "job-market\src\analyze\__init__.py"

Write-Host ""
Write-Host "Setup complete! All files created." -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. python job-market\src\collect\collect_wellfound.py --query `"data engineer`" --location India --max 10"
Write-Host "  2. python job-market\src\process\process_jobs.py"
Write-Host "  3. python job-market\src\analyze\skills_baseline.py"
Write-Host "  4. streamlit run job-market\app\streamlit_app.py"
