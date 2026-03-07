"""
normalize_titles.py
Cleans up messy job titles for display in reports and dashboards.
Run after process_jobs.py.

Usage: python job-market/src/analyze/normalize_titles.py
"""

import re
from pathlib import Path
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"

# Patterns to strip from titles
STRIP_PATTERNS = [
    # Location info embedded in title
    re.compile(r"\|\s*[A-Z][a-z]+.*$"),                    # "| Gurugram | Fresher..."
    re.compile(r"-\s*(bangalore|bengaluru|hyderabad|pune|delhi|mumbai|chennai|india|ncr|remote)\b.*$", re.I),
    re.compile(r"\bat\s+[A-Z][a-zA-Z\s]+$"),               # "at Tavant"
    re.compile(r"@\s*[A-Z][a-zA-Z\s&]+$"),                 # "@ Pune & Bangalore"
    # Noise words
    re.compile(r"\bopening\b|\bvacancy\b|\bopportunity\b|\bhiring\s+for\b|\bwalk.?in\b", re.I),
    re.compile(r"\burgent\b|\bimmediate\b|\bjoiner\b", re.I),
    # Level numbers like "Scientist 5"
    re.compile(r"\b(scientist|engineer|analyst|developer)\s+\d\b", re.I),
    # Trailing punctuation/separators
    re.compile(r"[\|\-–,]\s*$"),
]

# Title standardization map
TITLE_MAP = {
    r"llm\s+engineer":              "LLM Engineer",
    r"genai\s+engineer":            "GenAI Engineer",
    r"generative\s+ai\s+engineer":  "GenAI Engineer",
    r"ml\s+engineer":               "ML Engineer",
    r"machine\s+learning\s+engineer":"ML Engineer",
    r"data\s+engineer":             "Data Engineer",
    r"senior\s+data\s+engineer":    "Senior Data Engineer",
    r"data\s+scientist":            "Data Scientist",
    r"senior\s+data\s+scientist":   "Senior Data Scientist",
    r"data\s+analyst":              "Data Analyst",
    r"senior\s+data\s+analyst":     "Senior Data Analyst",
    r"business\s+analyst":          "Business Analyst",
    r"analytics\s+engineer":        "Analytics Engineer",
    r"mlops\s+engineer":            "MLOps Engineer",
    r"ai\s+engineer":               "AI Engineer",
    r"applied\s+scientist":         "Applied Scientist",
    r"research\s+scientist":        "Research Scientist",
    r"data\s+platform\s+engineer":  "Data Platform Engineer",
    r"etl\s+developer":             "ETL Developer",
    r"etl\s+engineer":              "ETL Engineer",
    r"bi\s+engineer":               "BI Engineer",
    r"bi\s+developer":              "BI Developer",
    r"junior\s+data\s+engineer":    "Junior Data Engineer",
    r"junior\s+data\s+analyst":     "Junior Data Analyst",
    r"junior\s+data\s+scientist":   "Junior Data Scientist",
    r"associate\s+data\s+engineer": "Associate Data Engineer",
    r"associate\s+data\s+analyst":  "Associate Data Analyst",
    r"fresher.*data\s+analyst":     "Data Analyst (Fresher)",
    r"data\s+analyst.*fresher":     "Data Analyst (Fresher)",
    r"fresher.*data\s+engineer":    "Data Engineer (Fresher)",
}

SENIORITY_PREFIXES = {
    r"\bsr\.?\s+": "Senior ",
    r"\bjr\.?\s+": "Junior ",
    r"\blead\s+":  "Lead ",
    r"\bstaff\s+": "Staff ",
    r"\bprincipal\s+": "Principal ",
}


def clean_title(title: str) -> str:
    if not title:
        return title

    t = title.strip()

    # Apply strip patterns
    for pat in STRIP_PATTERNS:
        t = pat.sub("", t).strip()

    # Normalize separators
    t = re.sub(r"\s{2,}", " ", t).strip(" |-–,")

    # Check against standard map
    t_lower = t.lower()
    for pattern, standard in TITLE_MAP.items():
        if re.search(pattern, t_lower):
            # Preserve seniority prefix if present
            prefix = ""
            for sp, sp_label in SENIORITY_PREFIXES.items():
                if re.search(sp, t_lower):
                    if sp_label.lower() not in standard.lower():
                        prefix = sp_label
                    break
            return prefix + standard

    # Title case cleanup
    if len(t) > 60:
        t = t[:57] + "..."

    return t


def main():
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            break
    else:
        print("[ERROR] No processed data found.")
        return

    df = pd.read_parquet(p)
    original = df["title"].copy()

    df["title_display"] = df["title"].apply(clean_title)

    changed = (df["title_display"] != original).sum()
    print(f"[NormTitles] Cleaned {changed}/{len(df)} titles")
    print(f"\nSample changes:")
    mask = df["title_display"] != original
    for orig, new in zip(original[mask].head(15), df["title_display"][mask].head(15)):
        print(f"  {orig[:60]:<60} → {new}")

    df.to_parquet(p, index=False)
    print(f"\n[NormTitles] Saved -> {p}")


if __name__ == "__main__":
    main()
