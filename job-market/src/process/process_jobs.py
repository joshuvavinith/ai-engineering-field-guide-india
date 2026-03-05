"""
process_jobs.py - Clean, normalize, deduplicate raw job data.
Usage: python job-market/src/process/process_jobs.py
"""
import argparse, hashlib, json, re
from pathlib import Path
import pandas as pd

# Fix: resolve from this file's location up to repo root
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent  # process -> src -> job-market -> root
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

print(f"[Process] Repo root: {REPO_ROOT}")
print(f"[Process] Raw dir:   {RAW_DIR}")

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
    "meesho": "unicorn", "groww": "unicorn", "zerodha": "unicorn",
    "zomato": "unicorn", "paytm": "unicorn",
    "krutrim": "startup", "sarvam": "startup",
    "tcs": "service", "infosys": "service", "wipro": "service", "hcl": "service",
    "walmart": "gcc", "jpmorgan": "gcc", "goldman": "gcc",
}
ROLE_PATTERNS = [
    ("genai-engineer",  r"genai|llm|generative ai|large language|langchain|rag"),
    ("mlops-engineer",  r"mlops|ml platform|ml infrastructure"),
    ("data-engineer",   r"data engineer|etl engineer|analytics engineer|pipeline engineer"),
    ("data-analyst",    r"data analyst|business analyst|bi analyst|bi engineer"),
    ("data-scientist",  r"data scientist|applied scientist|research scientist"),
    ("ml-engineer",     r"machine learning|ml engineer|ai engineer|deep learning"),
]
FLUFF = re.compile(r"\b(urgent|opening|vacancy|hiring|immediate)\b", re.IGNORECASE)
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
        print(f"  Reading: {f}")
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
    print(f"[Process] {len(df)} total, {df['is_duplicate'].sum()} duplicates flagged")
    return df

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(RAW_DIR))
    parser.add_argument("--output", default=str(PROCESSED_DIR / "jobs.parquet"))
    args = parser.parse_args()
    records = load_raw(args.input)
    if not records:
        print("[WARN] No raw data found. Run: python generate_sample_data.py")
        return
    df = process(records)
    df.to_parquet(args.output, index=False)
    df.to_csv(args.output.replace(".parquet", ".csv"), index=False)
    print(f"[Process] Saved -> {args.output}")
    print(f"\nBy role:\n{df[~df['is_duplicate']]['role_family'].value_counts().to_string()}")
    print(f"\nBy city:\n{df[~df['is_duplicate']]['location_city'].value_counts().head(8).to_string()}")

if __name__ == "__main__":
    main()
