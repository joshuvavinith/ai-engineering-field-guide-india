"""
process_jobs.py
Step 4: Clean, normalize, and deduplicate raw job data.

Reads:  data/raw/**/*.jsonl
Writes: data/processed/jobs.parquet  (and jobs.csv for convenience)

Usage:
    python process_jobs.py
    python process_jobs.py --input data/raw/wellfound --output data/processed/jobs.parquet
"""

import argparse
import hashlib
import json
import re
from pathlib import Path

import pandas as pd

# ── Path setup ───────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)


# ── Location normalization ────────────────────────────────────────────────────
CITY_ALIASES = {
    "bangalore": "Bengaluru", "bengaluru": "Bengaluru", "blr": "Bengaluru",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    "pune": "Pune",
    "delhi": "Delhi NCR", "new delhi": "Delhi NCR", "ncr": "Delhi NCR",
    "gurgaon": "Delhi NCR", "gurugram": "Delhi NCR", "noida": "Delhi NCR",
    "mumbai": "Mumbai", "bombay": "Mumbai", "bom": "Mumbai",
    "chennai": "Chennai", "madras": "Chennai",
    "kolkata": "Kolkata", "calcutta": "Kolkata",
    "ahmedabad": "Ahmedabad",
    "kochi": "Kochi", "cochin": "Kochi",
    "coimbatore": "Coimbatore",
    "jaipur": "Jaipur",
}

METRO_CITIES = {"Bengaluru", "Hyderabad", "Pune", "Delhi NCR", "Mumbai", "Chennai"}

STATE_MAP = {
    "Bengaluru": "Karnataka", "Hyderabad": "Telangana", "Pune": "Maharashtra",
    "Delhi NCR": "Delhi/NCR", "Mumbai": "Maharashtra", "Chennai": "Tamil Nadu",
    "Kolkata": "West Bengal", "Ahmedabad": "Gujarat", "Kochi": "Kerala",
}


def normalize_location(raw: str) -> tuple[str, str, str, bool]:
    """Returns (city, state, location_type, is_metro)."""
    if not raw:
        return "", "", "unknown", False
    text = raw.lower()

    loc_type = "unknown"
    if "remote" in text:
        loc_type = "remote"
    elif "hybrid" in text:
        loc_type = "hybrid"
    else:
        loc_type = "onsite"

    city = ""
    for alias, canonical in CITY_ALIASES.items():
        if alias in text:
            city = canonical
            break
    if not city and "india" in text:
        city = "India (unspecified)"

    state = STATE_MAP.get(city, "")
    metro = city in METRO_CITIES
    return city, state, loc_type, metro


# ── Title normalization ───────────────────────────────────────────────────────
FLUFF_WORDS = re.compile(
    r"\b(urgent|opening|vacancy|opportunity|role|position|immediate|hiring|"
    r"we are looking for|join us|india|bangalore|hyderabad|pune|remote)\b",
    re.IGNORECASE,
)

def normalize_title(title: str) -> str:
    t = title.lower().strip()
    t = FLUFF_WORDS.sub("", t)
    t = re.sub(r"\s+", " ", t).strip(" -|,")
    return t


# ── Role family classification ────────────────────────────────────────────────
ROLE_PATTERNS = [
    ("genai-engineer",  r"genai|llm|generative ai|large language|langchain|rag"),
    ("mlops-engineer",  r"mlops|ml platform|ml infrastructure|ml engineer.*platform|platform.*ml"),
    ("data-engineer",   r"data engineer|etl engineer|analytics engineer|pipeline engineer|data platform"),
    ("data-analyst",    r"data analyst|business analyst|bi analyst|bi engineer|business intelligence"),
    ("data-scientist",  r"data scientist|applied scientist|research scientist|decision scientist"),
    ("ml-engineer",     r"machine learning|ml engineer|ai engineer|deep learning|computer vision|nlp engineer"),
]

def classify_role(title: str) -> str:
    t = title.lower()
    for family, pattern in ROLE_PATTERNS:
        if re.search(pattern, t):
            return family
    return "other"


# ── Seniority classification ──────────────────────────────────────────────────
def classify_seniority(title: str, experience_raw: str = "") -> str:
    text = (title + " " + (experience_raw or "")).lower()
    if re.search(r"staff|principal|distinguished|fellow", text):
        return "staff"
    if re.search(r"\bsenior\b|sr\.|lead\b|6|7|8|9|10", text):
        return "senior"
    if re.search(r"\bjunior\b|jr\.|associate\b|1-3|2-4", text):
        return "junior"
    if re.search(r"fresher|graduate|intern|0-1|entry", text):
        return "fresher"
    if re.search(r"3-5|4-6|mid.level", text):
        return "mid"
    return "unknown"


# ── Company type lookup ───────────────────────────────────────────────────────
COMPANY_TYPES = {
    "google": "faang", "amazon": "faang", "microsoft": "faang",
    "meta": "faang", "apple": "faang",
    "flipkart": "unicorn", "swiggy": "unicorn", "razorpay": "unicorn",
    "phonepe": "unicorn", "cred": "unicorn", "zepto": "unicorn",
    "meesho": "unicorn", "groww": "unicorn", "zerodha": "unicorn",
    "paytm": "unicorn", "ola": "unicorn",
    "krutrim": "startup", "sarvam": "startup", "yellow.ai": "startup",
    "tcs": "service", "infosys": "service", "wipro": "service",
    "hcl": "service", "cognizant": "service", "accenture": "gcc",
    "jpmorgan": "gcc", "goldman sachs": "gcc", "hsbc": "gcc",
    "walmart": "gcc", "walmart labs": "gcc",
}

def classify_company(company: str) -> str:
    c = company.lower().strip()
    for name, ctype in COMPANY_TYPES.items():
        if name in c:
            return ctype
    return "other"


# ── Description cleaning ──────────────────────────────────────────────────────
HTML_TAG = re.compile(r"<[^>]+>")
WHITESPACE = re.compile(r"\s+")

def clean_description(raw: str) -> str:
    text = HTML_TAG.sub(" ", raw or "")
    text = WHITESPACE.sub(" ", text).strip()
    return text


# ── Experience parsing ────────────────────────────────────────────────────────
EXP_PATTERN = re.compile(r"(\d+)\s*[-–to]+\s*(\d+)\s*(?:years?|yrs?)", re.IGNORECASE)
EXP_SINGLE  = re.compile(r"(\d+)\+?\s*(?:years?|yrs?)", re.IGNORECASE)

def parse_experience(raw: str) -> tuple[int | None, int | None]:
    if not raw:
        return None, None
    m = EXP_PATTERN.search(raw)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = EXP_SINGLE.search(raw)
    if m:
        val = int(m.group(1))
        return val, val + 3
    return None, None


# ── Deduplication ─────────────────────────────────────────────────────────────
def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """
    Mark duplicates based on (company, title_normalized, location_city).
    Keep earliest scraped record as canonical.
    """
    df = df.sort_values("date_scraped")
    dupe_key = df["company"].str.lower() + "|" + df["title_normalized"] + "|" + df["location_city"].str.lower()
    seen = {}
    is_dupe = []
    dupe_of = []
    for idx, (key, job_id) in enumerate(zip(dupe_key, df["job_id"])):
        if key in seen:
            is_dupe.append(True)
            dupe_of.append(seen[key])
        else:
            seen[key] = job_id
            is_dupe.append(False)
            dupe_of.append(None)
    df["is_duplicate"] = is_dupe
    df["duplicate_of"] = dupe_of
    return df


# ── ID generation ─────────────────────────────────────────────────────────────
def make_job_id(source: str, url: str, date_scraped: str) -> str:
    raw = f"{source}|{url}|{date_scraped}"
    return hashlib.md5(raw.encode()).hexdigest()[:8]


# ── Main pipeline ─────────────────────────────────────────────────────────────
def load_raw(raw_dir: Path) -> list[dict]:
    records = []
    jsonl_files = list(raw_dir.rglob("*.jsonl"))
    print(f"[Process] Found {len(jsonl_files)} JSONL files in {raw_dir}")
    for f in jsonl_files:
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
    print(f"[Process] Loaded {len(records)} raw records")
    return records


def process(records: list[dict]) -> pd.DataFrame:
    rows = []
    for r in records:
        city, state, loc_type, metro = normalize_location(r.get("location", ""))
        exp_min, exp_max = parse_experience(r.get("experience_raw", ""))
        title_norm = normalize_title(r.get("title", ""))
        desc_clean = clean_description(r.get("description_raw", ""))
        job_id = make_job_id(r.get("source", ""), r.get("source_url", ""), r.get("date_scraped", ""))

        row = {
            "job_id": r.get("job_id", job_id),
            "source": r.get("source", ""),
            "source_url": r.get("source_url", ""),
            "date_scraped": r.get("date_scraped", ""),
            "date_posted": r.get("date_posted"),
            "company": r.get("company", "").strip(),
            "company_type": classify_company(r.get("company", "")),
            "title": r.get("title", "").strip(),
            "title_normalized": title_norm,
            "role_family": classify_role(r.get("title", "")),
            "seniority": classify_seniority(r.get("title", ""), r.get("experience_raw", "")),
            "location": r.get("location", ""),
            "location_city": city,
            "location_state": state,
            "location_type": loc_type,
            "metro": metro,
            "employment_type": r.get("employment_type", "full-time"),
            "experience_raw": r.get("experience_raw"),
            "experience_min_years": exp_min,
            "experience_max_years": exp_max,
            "salary_raw": r.get("salary_raw"),
            "description_clean": desc_clean,
            "description_raw": r.get("description_raw", ""),
            "skills_raw": json.dumps(r.get("skills_raw", [])),
            "skills_extracted": json.dumps(r.get("skills_extracted", [])),
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    df = deduplicate(df)
    print(f"[Process] {len(df)} total rows, {df['is_duplicate'].sum()} duplicates flagged")
    return df


def save(df: pd.DataFrame, out_path: Path):
    df.to_parquet(out_path, index=False)
    csv_path = out_path.with_suffix(".csv")
    df.to_csv(csv_path, index=False)
    print(f"[Process] Saved → {out_path}")
    print(f"[Process] Saved → {csv_path}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(RAW_DIR), help="Raw data directory")
    parser.add_argument("--output", default=str(PROCESSED_DIR / "jobs.parquet"), help="Output parquet path")
    args = parser.parse_args()

    records = load_raw(Path(args.input))
    if not records:
        print("[WARN] No records found. Run collectors first: make collect")
        return

    df = process(records)
    save(df, Path(args.output))

    # Summary
    print("\n── Summary ────────────────────────────────────")
    print(f"Total jobs:       {len(df)}")
    print(f"Unique jobs:      {(~df['is_duplicate']).sum()}")
    print(f"\nBy role family:\n{df[~df['is_duplicate']]['role_family'].value_counts().to_string()}")
    print(f"\nBy city:\n{df[~df['is_duplicate']]['location_city'].value_counts().head(8).to_string()}")


if __name__ == "__main__":
    main()
