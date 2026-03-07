"""
enrich_jobs.py
Post-processing enrichment step:
- Infers seniority from JD text when experience_raw is missing
- Fixes "other" role family using description keywords
- Fixes missing city using full location string

Run AFTER process_jobs.py and skills_baseline.py:
    python job-market/src/analyze/enrich_jobs.py
"""

import json, re
from pathlib import Path
import pandas as pd
from tqdm import tqdm

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
PROCESSED_DIR = REPO_ROOT / "data" / "processed"

# ── Experience patterns in JD text ────────────────────────────────────────────
# These appear inside job descriptions when experience_raw field is empty

JD_EXP_PATTERNS = [
    # "10+ years", "10 or more years"
    (re.compile(r"\b(1[0-9]|20)\+?\s*(?:or more\s*)?years?\s*(?:of\s*)?(?:experience|exp)", re.I), "staff"),
    # "8-10 years", "7+ years"
    (re.compile(r"\b([7-9]|10)\+?\s*(?:to\s*\d+)?\s*years?\s*(?:of\s*)?(?:experience|exp)", re.I), "senior"),
    # "5-7 years", "5+ years"
    (re.compile(r"\b[5-6]\+?\s*(?:to\s*\d+)?\s*years?\s*(?:of\s*)?(?:experience|exp)", re.I), "senior"),
    # "3-5 years", "3+ years"
    (re.compile(r"\b[3-4]\+?\s*(?:to\s*\d+)?\s*years?\s*(?:of\s*)?(?:experience|exp)", re.I), "mid"),
    # "1-3 years", "2 years"
    (re.compile(r"\b[1-2]\+?\s*(?:to\s*[34])?\s*years?\s*(?:of\s*)?(?:experience|exp)", re.I), "junior"),
    # "0-1 years", "fresher", "fresh graduate", "no experience"
    (re.compile(r"\b0\s*[-–to]\s*[12]\s*years?|fresher|fresh\s+graduate|no\s+(?:prior\s+)?experience|entry.?level", re.I), "fresher"),
]

# Title patterns for seniority
TITLE_SENIORITY = [
    (re.compile(r"\bstaff\b|\bprincipal\b|\bdistinguished\b|\barchitect\b|\bvp\b|\bdirector\b", re.I), "staff"),
    (re.compile(r"\bsenior\b|\bsr\.?\b|\blead\b|\bmanager\b|\bhead\b", re.I), "senior"),
    (re.compile(r"\bjunior\b|\bjr\.?\b|\bassociate\b", re.I), "junior"),
    (re.compile(r"\bfresher\b|\bgraduate\b|\btrainee\b|\bintern\b", re.I), "fresher"),
    (re.compile(r"\biii\b|\b3\b", re.I), "senior"),
    (re.compile(r"\bii\b|\b2\b", re.I), "mid"),
    (re.compile(r"\bi\b|\b1\b", re.I), "junior"),
]

def infer_seniority_from_text(title: str, description: str) -> str:
    """Infer seniority from JD text when experience_raw is missing."""
    # 1. Try JD description patterns
    for pattern, level in JD_EXP_PATTERNS:
        if pattern.search(description or ""):
            return level
    # 2. Try title patterns
    for pattern, level in TITLE_SENIORITY:
        if pattern.search(title or ""):
            return level
    return "unknown"


# ── Role family from description ──────────────────────────────────────────────
ROLE_PATTERNS_EXTENDED = [
    ("genai-engineer",  re.compile(r"genai|llm|generative.?ai|large.?language|langchain|\brag\b|prompt.?engineer|gpt|chatgpt|vector.?db|embedding", re.I)),
    ("mlops-engineer",  re.compile(r"mlops|ml.?platform|ml.?infrastructure|model.?deployment|model.?monitoring|feature.?store|kubeflow|mlflow.*deploy", re.I)),
    ("data-engineer",   re.compile(r"data.?engineer|etl|elt|data.?pipeline|data.?warehouse|data.?lake|spark|kafka|airflow|dbt|databricks|snowflake|bigquery|redshift|data.?ingestion|data.?integration", re.I)),
    ("data-analyst",    re.compile(r"data.?anal|business.?anal|bi.?anal|bi.?engineer|business.?intelligence|tableau|power.?bi|looker|dashboard|reporting|sql.*analyt|analyt.*sql", re.I)),
    ("data-scientist",  re.compile(r"data.?scientist|applied.?scientist|research.?scientist|statistical.?model|predictive.?model|a.?b.?test|experimentation|hypothesis", re.I)),
    ("ml-engineer",     re.compile(r"machine.?learning|ml.?engineer|ai.?engineer|deep.?learning|neural.?network|computer.?vision|nlp|natural.?language|pytorch|tensorflow|model.?train", re.I)),
]

def infer_role_from_description(title: str, description: str) -> str:
    text = (title + " " + (description or "")[:1000]).lower()
    for family, pattern in ROLE_PATTERNS_EXTENDED:
        if pattern.search(text):
            return family
    return "other"


# ── Location city from full location string ───────────────────────────────────
CITY_PATTERNS = {
    "Bengaluru": re.compile(r"bangalore|bengaluru|blr", re.I),
    "Hyderabad": re.compile(r"hyderabad|hyd\b", re.I),
    "Pune":      re.compile(r"\bpune\b", re.I),
    "Delhi NCR": re.compile(r"delhi|ncr|gurgaon|gurugram|noida|faridabad", re.I),
    "Mumbai":    re.compile(r"mumbai|bombay", re.I),
    "Chennai":   re.compile(r"chennai|madras", re.I),
    "Kolkata":   re.compile(r"kolkata|calcutta", re.I),
    "Kochi":     re.compile(r"kochi|cochin|ernakulam", re.I),
    "Ahmedabad": re.compile(r"ahmedabad", re.I),
    "Coimbatore":re.compile(r"coimbatore", re.I),
    "Jaipur":    re.compile(r"jaipur", re.I),
    "Indore":    re.compile(r"indore", re.I),
    "Nagpur":    re.compile(r"nagpur", re.I),
}
METRO = {"Bengaluru", "Hyderabad", "Pune", "Delhi NCR", "Mumbai", "Chennai"}
STATE_MAP = {
    "Bengaluru": "Karnataka", "Hyderabad": "Telangana", "Pune": "Maharashtra",
    "Delhi NCR": "Delhi/NCR", "Mumbai": "Maharashtra", "Chennai": "Tamil Nadu",
    "Kolkata": "West Bengal", "Kochi": "Kerala", "Ahmedabad": "Gujarat",
}

def infer_city(location_raw: str, existing_city: str) -> tuple:
    if existing_city and existing_city.strip():
        return existing_city, STATE_MAP.get(existing_city, ""), existing_city in METRO
    text = str(location_raw or "")
    for city, pattern in CITY_PATTERNS.items():
        if pattern.search(text):
            return city, STATE_MAP.get(city, ""), city in METRO
    # Remote
    if re.search(r"remote|work.?from.?home|wfh", text, re.I):
        return "Remote", "", False
    return "", "", False


# ── Main enrichment ────────────────────────────────────────────────────────────
def enrich(df: pd.DataFrame) -> pd.DataFrame:
    print(f"[Enrich] Processing {len(df)} jobs...")

    seniority_fixed = 0
    role_fixed = 0
    city_fixed = 0

    for idx, row in tqdm(df.iterrows(), total=len(df), desc="Enriching"):

        desc = str(row.get("description_clean", "") or row.get("description_raw", "") or "")

        # 1. Fix unknown seniority
        if row["seniority"] == "unknown":
            inferred = infer_seniority_from_text(row["title"], desc)
            if inferred != "unknown":
                df.at[idx, "seniority"] = inferred
                seniority_fixed += 1

        # 2. Fix "other" role family
        if row["role_family"] == "other":
            inferred = infer_role_from_description(row["title"], desc)
            if inferred != "other":
                df.at[idx, "role_family"] = inferred
                role_fixed += 1

        # 3. Fix missing city
        if not str(row.get("location_city", "")).strip():
            city, state, metro = infer_city(row.get("location", ""), "")
            if city:
                df.at[idx, "location_city"]  = city
                df.at[idx, "location_state"] = state
                df.at[idx, "metro"]          = metro
                city_fixed += 1

    print(f"[Enrich] Seniority fixed:   {seniority_fixed}")
    print(f"[Enrich] Role family fixed: {role_fixed}")
    print(f"[Enrich] City fixed:        {city_fixed}")
    return df


def main():
    # Try enriched file first, fall back to base
    input_path = PROCESSED_DIR / "jobs_with_skills.parquet"
    if not input_path.exists():
        input_path = PROCESSED_DIR / "jobs.parquet"
    if not input_path.exists():
        print("[ERROR] No processed data found. Run process_jobs.py first.")
        return

    print(f"[Enrich] Reading {input_path}")
    df = pd.read_parquet(input_path)
    unique = df[~df["is_duplicate"]]

    print(f"\n── Before enrichment ──────────────────────────")
    print(f"Seniority unknowns: {(unique['seniority'] == 'unknown').sum()}")
    print(f"Role 'other':       {(unique['role_family'] == 'other').sum()}")
    print(f"Missing city:       {(unique['location_city'].str.strip() == '').sum()}")

    df = enrich(df)

    unique = df[~df["is_duplicate"]]
    print(f"\n── After enrichment ───────────────────────────")
    print(f"\nSeniority:\n{unique['seniority'].value_counts().to_string()}")
    print(f"\nRole Family:\n{unique['role_family'].value_counts().to_string()}")
    print(f"\nCity:\n{unique['location_city'].value_counts().head(10).to_string()}")

    # Save
    out = input_path  # overwrite in place
    df.to_parquet(out, index=False)
    df.to_csv(out.with_suffix(".csv"), index=False)
    print(f"\n[Enrich] Saved -> {out}")


if __name__ == "__main__":
    main()
