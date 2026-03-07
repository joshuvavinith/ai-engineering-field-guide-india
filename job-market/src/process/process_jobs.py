"""
process_jobs.py - Fixed seniority classification using experience years, not just title.
Also adds full JD parsing for responsibilities, requirements, and skills.

Usage: python job-market/src/process/process_jobs.py
"""
import argparse, hashlib, json, re
from pathlib import Path
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

print(f"[Process] Repo root: {REPO_ROOT}")
print(f"[Process] Raw dir:   {RAW_DIR}")

# ── Location normalization ─────────────────────────────────────────────────────
CITY_ALIASES = {
    "bangalore": "Bengaluru", "bengaluru": "Bengaluru", "blr": "Bengaluru",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad", "pune": "Pune",
    "delhi": "Delhi NCR", "new delhi": "Delhi NCR", "ncr": "Delhi NCR",
    "gurgaon": "Delhi NCR", "gurugram": "Delhi NCR", "noida": "Delhi NCR",
    "mumbai": "Mumbai", "bombay": "Mumbai", "chennai": "Chennai",
    "madras": "Chennai", "kolkata": "Kolkata", "kochi": "Kochi",
    "cochin": "Kochi", "coimbatore": "Coimbatore", "jaipur": "Jaipur",
    "ahmedabad": "Ahmedabad", "indore": "Indore", "nagpur": "Nagpur",
    "vizag": "Visakhapatnam", "visakhapatnam": "Visakhapatnam",
    "trivandrum": "Thiruvananthapuram", "thiruvananthapuram": "Thiruvananthapuram",
}
METRO_CITIES = {"Bengaluru", "Hyderabad", "Pune", "Delhi NCR", "Mumbai", "Chennai"}
STATE_MAP = {
    "Bengaluru": "Karnataka", "Hyderabad": "Telangana", "Pune": "Maharashtra",
    "Delhi NCR": "Delhi/NCR", "Mumbai": "Maharashtra", "Chennai": "Tamil Nadu",
    "Kolkata": "West Bengal", "Kochi": "Kerala", "Ahmedabad": "Gujarat",
}

def normalize_location(raw: str):
    if not raw:
        return "", "", "unknown", False
    text = raw.lower()
    loc_type = "remote" if "remote" in text else "hybrid" if "hybrid" in text else "onsite"
    city = next((v for k, v in CITY_ALIASES.items() if k in text), "")
    # Multi-city postings — pick first city
    if not city:
        for k, v in CITY_ALIASES.items():
            if k in text:
                city = v
                break
    return city, STATE_MAP.get(city, ""), loc_type, city in METRO_CITIES


# ── Experience parsing ─────────────────────────────────────────────────────────
EXP_RANGE  = re.compile(r"(\d+)\s*(?:to|-|–)\s*(\d+)\s*(?:years?|yrs?)", re.IGNORECASE)
EXP_PLUS   = re.compile(r"(\d+)\+\s*(?:years?|yrs?)", re.IGNORECASE)
EXP_SINGLE = re.compile(r"(\d+)\s*(?:years?|yrs?)", re.IGNORECASE)

def parse_experience(raw: str) -> tuple:
    """Returns (min_years, max_years) as integers."""
    if not raw:
        return None, None
    # "10 to 15 years" or "10-15 years"
    m = EXP_RANGE.search(raw)
    if m:
        return int(m.group(1)), int(m.group(2))
    # "5+ years"
    m = EXP_PLUS.search(raw)
    if m:
        v = int(m.group(1))
        return v, v + 4
    # "5 years"
    m = EXP_SINGLE.search(raw)
    if m:
        v = int(m.group(1))
        return v, v
    return None, None


# ── Seniority classification (experience-first, title-fallback) ───────────────
def classify_seniority(title: str, exp_raw: str = "",
                        exp_min: int = None, exp_max: int = None) -> str:
    """
    Priority order:
    1. Use actual experience years if available (most reliable)
    2. Fall back to title keywords
    3. Fall back to experience string parsing
    """
    # Use numeric experience if available
    exp_years = exp_min  # use minimum as the baseline

    if exp_years is not None:
        if exp_years == 0:
            return "fresher"
        elif exp_years <= 2:
            return "junior"
        elif exp_years <= 5:
            return "mid"
        elif exp_years <= 9:
            return "senior"
        else:  # 10+
            return "staff"

    # Fall back to title keywords
    t = title.lower()
    if re.search(r"\bstaff\b|\bprincipal\b|\bdistinguished\b|\bfellow\b|\barchitect\b", t):
        return "staff"
    if re.search(r"\bsenior\b|\bsr\b|\blead\b|\bmanager\b|\bhead of\b", t):
        return "senior"
    if re.search(r"\bjunior\b|\bjr\b|\bassociate\b", t):
        return "junior"
    if re.search(r"\bfresher\b|\bgraduate\b|\btraineee?\b|\bintern\b|\bentry.level\b", t):
        return "fresher"

    # Fall back to experience string
    if exp_raw:
        text = exp_raw.lower()
        if re.search(r"\b0\b|fresher|no experience|graduate", text):
            return "fresher"
        if re.search(r"\b[12]\b|\b1-2\b|\b0-2\b", text):
            return "junior"
        if re.search(r"\b[3-5]\b|\b2-4\b|\b3-5\b|\b4-6\b", text):
            return "mid"
        if re.search(r"\b[6-9]\b|\b5-8\b|\b6-8\b|\b7-10\b", text):
            return "senior"
        if re.search(r"\b1[0-9]\b|\b10\+", text):
            return "staff"

    return "unknown"


# ── Role family classification ─────────────────────────────────────────────────
ROLE_PATTERNS = [
    ("genai-engineer",  r"genai|llm|generative.?ai|large.?language|langchain|\brag\b|prompt.?engineer"),
    ("mlops-engineer",  r"mlops|ml.?platform|ml.?infrastructure|ai.?platform"),
    ("data-engineer",   r"data.?engineer|etl.?developer|etl.?engineer|analytics.?engineer|pipeline.?engineer|data.?platform"),
    ("data-analyst",    r"data.?analyst|business.?analyst|bi.?analyst|bi.?engineer|business.?intelligence|analytics.?analyst"),
    ("data-scientist",  r"data.?scientist|applied.?scientist|research.?scientist|decision.?scientist"),
    ("ml-engineer",     r"machine.?learning|ml.?engineer|ai.?engineer|deep.?learning|computer.?vision|nlp.?engineer"),
]

def classify_role(title: str, description: str = "") -> str:
    text = (title + " " + description[:500]).lower()
    for family, pattern in ROLE_PATTERNS:
        if re.search(pattern, text):
            return family
    return "other"


# ── Company type ───────────────────────────────────────────────────────────────
COMPANY_TYPES = {
    "google": "faang", "amazon": "faang", "microsoft": "faang",
    "meta": "faang", "apple": "faang",
    "flipkart": "unicorn", "swiggy": "unicorn", "razorpay": "unicorn",
    "phonepe": "unicorn", "cred": "unicorn", "zepto": "unicorn",
    "meesho": "unicorn", "groww": "unicorn", "zerodha": "unicorn",
    "zomato": "unicorn", "paytm": "unicorn", "ola": "unicorn",
    "byju": "unicorn", "unacademy": "unicorn", "dream11": "unicorn",
    "krutrim": "startup", "sarvam": "startup", "yellow.ai": "startup",
    "observe.ai": "startup",
    "tcs": "service", "infosys": "service", "wipro": "service",
    "hcl": "service", "cognizant": "service", "capgemini": "service",
    "accenture": "gcc", "jpmorgan": "gcc", "goldman": "gcc",
    "hsbc": "gcc", "walmart": "gcc", "target": "gcc", "ey": "gcc",
    "deloitte": "gcc", "pwc": "gcc", "kpmg": "gcc",
}

def classify_company(company: str) -> str:
    c = company.lower()
    return next((v for k, v in COMPANY_TYPES.items() if k in c), "other")


# ── JD full analysis ───────────────────────────────────────────────────────────
# Extract structured fields from raw description text

SECTION_HEADERS = re.compile(
    r"(responsibilities|what you.ll do|your role|duties|"
    r"requirements|qualifications|what we.re looking for|"
    r"skills required|must have|good to have|nice to have|"
    r"about the role|job description|overview)",
    re.IGNORECASE
)

BULLET_LINE = re.compile(r"^\s*[-•*▪►✓✔]\s+(.+)$", re.MULTILINE)
NUMBERED_LINE = re.compile(r"^\s*\d+[.)]\s+(.+)$", re.MULTILINE)

def extract_bullets(text: str) -> list[str]:
    """Extract bullet points or numbered items from text."""
    bullets = BULLET_LINE.findall(text)
    numbered = NUMBERED_LINE.findall(text)
    combined = bullets + numbered
    # Clean up
    return [b.strip() for b in combined if len(b.strip()) > 10][:10]

def parse_jd_sections(description: str) -> dict:
    """
    Split JD into sections: responsibilities, requirements, nice-to-have.
    Returns dict with lists of bullet points per section.
    """
    if not description or len(description) < 50:
        return {"responsibilities": [], "requirements": [], "nice_to_have": []}

    sections = {"responsibilities": [], "requirements": [], "nice_to_have": []}

    # Split on section headers
    parts = SECTION_HEADERS.split(description)

    current_section = None
    for part in parts:
        part_lower = part.lower().strip()

        # Identify section type
        if re.search(r"responsibilit|what you.ll do|your role|duties", part_lower):
            current_section = "responsibilities"
        elif re.search(r"nice.to.have|good.to.have|bonus|preferred", part_lower):
            current_section = "nice_to_have"
        elif re.search(r"requirement|qualification|looking for|must.have|skills required", part_lower):
            current_section = "requirements"
        elif current_section and len(part.strip()) > 20:
            # Content for current section
            bullets = extract_bullets(part)
            if bullets:
                sections[current_section].extend(bullets)
            elif current_section and len(sections[current_section]) == 0:
                # No bullets found — split on newlines
                lines = [l.strip() for l in part.split("\n") if len(l.strip()) > 15]
                sections[current_section].extend(lines[:8])

    # Deduplicate
    for key in sections:
        seen = set()
        deduped = []
        for item in sections[key]:
            if item.lower() not in seen:
                seen.add(item.lower())
                deduped.append(item)
        sections[key] = deduped[:8]

    return sections


def extract_education(description: str) -> str:
    """Extract education requirements from JD."""
    patterns = [
        r"(b\.?tech|b\.?e\.?|bachelor|b\.?sc\.?|m\.?tech|m\.?s\.?|master|mba|phd|doctorate)",
        r"(computer science|information technology|electronics|electrical|statistics|mathematics)",
    ]
    found = []
    for p in patterns:
        matches = re.findall(p, description, re.IGNORECASE)
        found.extend(matches)
    if found:
        return ", ".join(set(m.upper() for m in found[:3]))
    return ""


def clean_description(raw: str) -> str:
    HTML_TAG = re.compile(r"<[^>]+>")
    text = HTML_TAG.sub(" ", raw or "")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def make_id(source, url, date_scraped):
    return hashlib.md5(f"{source}|{url}|{date_scraped}".encode()).hexdigest()[:8]


# ── Deduplication ──────────────────────────────────────────────────────────────
def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values("date_scraped")
    key = (df["company"].str.lower() + "|" +
           df["title_normalized"] + "|" +
           df["location_city"].str.lower())
    seen, is_dupe, dupe_of = {}, [], []
    for k, jid in zip(key, df["job_id"]):
        if k in seen:
            is_dupe.append(True)
            dupe_of.append(seen[k])
        else:
            seen[k] = jid
            is_dupe.append(False)
            dupe_of.append(None)
    df["is_duplicate"] = is_dupe
    df["duplicate_of"] = dupe_of
    return df


# ── Load raw data ──────────────────────────────────────────────────────────────
def load_raw(raw_dir: Path) -> list[dict]:
    records = []
    files = list(raw_dir.rglob("*.jsonl"))
    print(f"[Process] Found {len(files)} JSONL files")
    for f in files:
        print(f"  Reading: {f.name}")
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    try:
                        records.append(json.loads(line))
                    except:
                        pass
    print(f"[Process] Loaded {len(records)} raw records")
    return records


# ── Main processing ────────────────────────────────────────────────────────────
def process(records: list[dict]) -> pd.DataFrame:
    rows = []
    seniority_corrections = 0

    for r in records:
        city, state, loc_type, metro = normalize_location(r.get("location", ""))
        exp_min, exp_max = parse_experience(r.get("experience_raw", ""))

        title = r.get("title", "").strip()
        title_norm = re.sub(r"\b(urgent|opening|vacancy|hiring|immediate)\b", "",
                            title.lower(), flags=re.IGNORECASE).strip()

        desc_raw   = r.get("description_raw", "")
        desc_clean = clean_description(desc_raw)

        # Full JD analysis
        jd_sections = parse_jd_sections(desc_clean)
        education   = extract_education(desc_clean)

        # Seniority — use experience years as primary signal
        old_seniority = r.get("seniority", "")
        seniority = classify_seniority(
            title=title,
            exp_raw=r.get("experience_raw", ""),
            exp_min=exp_min,
            exp_max=exp_max,
        )
        if old_seniority and old_seniority != seniority:
            seniority_corrections += 1

        rows.append({
            "job_id":       make_id(r.get("source",""), r.get("source_url",""), r.get("date_scraped","")),
            "source":       r.get("source", ""),
            "source_url":   r.get("source_url", ""),
            "date_scraped": r.get("date_scraped", ""),
            "date_posted":  r.get("date_posted"),
            "company":      r.get("company", "").strip(),
            "company_type": classify_company(r.get("company", "")),
            "title":        title,
            "title_normalized": title_norm,
            "role_family":  classify_role(title, desc_clean),
            "seniority":    seniority,
            "location":     r.get("location", ""),
            "location_city": city,
            "location_state": state,
            "location_type": loc_type,
            "metro":        metro,
            "employment_type": r.get("employment_type", "full-time"),
            "experience_raw":  r.get("experience_raw"),
            "experience_min_years": exp_min,
            "experience_max_years": exp_max,
            "salary_raw":   r.get("salary_raw"),
            "salary_min_lpa": r.get("salary_min_lpa"),
            "salary_max_lpa": r.get("salary_max_lpa"),
            "description_clean": desc_clean,
            "description_raw":   desc_raw,
            "skills_raw":        json.dumps(r.get("skills_raw", [])),
            "skills_extracted":  json.dumps([]),
            # Structured JD fields
            "responsibilities": json.dumps(jd_sections["responsibilities"]),
            "requirements":     json.dumps(jd_sections["requirements"]),
            "nice_to_have":     json.dumps(jd_sections["nice_to_have"]),
            "education":        education,
            "is_duplicate":     False,
            "duplicate_of":     None,
        })

    df = pd.DataFrame(rows)
    df = deduplicate(df)

    print(f"[Process] {len(df)} total rows, {df['is_duplicate'].sum()} duplicates")
    print(f"[Process] Seniority corrections applied: {seniority_corrections}")
    return df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input",  default=str(RAW_DIR))
    parser.add_argument("--output", default=str(PROCESSED_DIR / "jobs.parquet"))
    args = parser.parse_args()

    records = load_raw(Path(args.input))
    if not records:
        print("[WARN] No raw data. Run a collector first.")
        return

    df = process(records)
    df.to_parquet(args.output, index=False)
    df.to_csv(args.output.replace(".parquet", ".csv"), index=False)
    print(f"[Process] Saved -> {args.output}")

    # Summary
    print(f"\n── Seniority Distribution ─────────────────────")
    print(df[~df["is_duplicate"]]["seniority"].value_counts().to_string())
    print(f"\n── Role Family ────────────────────────────────")
    print(df[~df["is_duplicate"]]["role_family"].value_counts().to_string())
    print(f"\n── City ───────────────────────────────────────")
    print(df[~df["is_duplicate"]]["location_city"].value_counts().head(8).to_string())
    print(f"\n── Experience Range Sample ────────────────────")
    sample = df[df["experience_min_years"].notna()][
        ["title", "experience_raw", "experience_min_years", "seniority"]
    ].head(10)
    print(sample.to_string(index=False))


if __name__ == "__main__":
    main()
