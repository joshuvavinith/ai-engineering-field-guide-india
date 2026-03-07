"""
fix_role_family.py
Re-classifies jobs stuck in 'other' role_family using improved title + description matching.
Run AFTER process_jobs.py, BEFORE generate_report.py.

Usage:
    python job-market/src/analyze/fix_role_family.py
"""

import json, re
from pathlib import Path
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"

# ── Role family rules — ORDER MATTERS (first match wins) ─────────────────────
# Each rule: (role_family, [regex patterns])
ROLE_RULES = [
    ("mlops-engineer", [
        r"\bmlops\b", r"\bml ops\b", r"\bml platform\b",
        r"\bmodel deploy", r"\bmodel serving", r"\bkubeflow\b",
        r"\bfeature store\b.*engineer", r"\bplatform engineer.*ml\b",
    ]),
    ("genai-engineer", [
        r"\bgenai\b", r"\bgenerative ai\b", r"\bgen ai\b",
        r"\bllm engineer", r"\bai engineer\b", r"\blarge language model",
        r"\bprompt engineer", r"\brag engineer", r"\bagent.*engineer",
        r"\bai.*engineer\b", r"\bengineering.*llm\b",
        r"\bai research engineer\b",
    ]),
    ("ml-engineer", [
        r"\bml engineer\b", r"\bmachine learning engineer\b",
        r"\bapplied.*scientist\b", r"\bresearch engineer\b",
        r"\bdeep learning engineer\b", r"\bcv engineer\b",
        r"\bnlp engineer\b", r"\bcomputer vision engineer\b",
        r"\bai.*ml.*engineer\b", r"\bml.*software engineer\b",
    ]),
    ("data-scientist", [
        r"\bdata scientist\b", r"\bdata science\b",
        r"\bquantitative analyst\b", r"\bquant.*analyst\b",
        r"\bstatistician\b", r"\bresearch scientist\b",
        r"\bpredictive.*model", r"\banalytics scientist\b",
    ]),
    ("data-engineer", [
        r"\bdata engineer\b", r"\bdata engineering\b",
        r"\betl.*developer\b", r"\belt.*developer\b",
        r"\bpipeline engineer\b", r"\bdataops\b",
        r"\bbig data.*engineer\b", r"\bdata.*platform.*engineer\b",
        r"\bspark.*engineer\b", r"\bkafka.*engineer\b",
        r"\bairflow.*engineer\b", r"\bdbt.*engineer\b",
        r"\banalytics engineer\b",
    ]),
    ("data-analyst", [
        r"\bdata analyst\b", r"\bbusiness analyst\b",
        r"\bbi analyst\b", r"\bbusiness intelligence\b",
        r"\breporting analyst\b", r"\banalytics analyst\b",
        r"\bsql analyst\b", r"\binsights analyst\b",
        r"\bproduct analyst\b", r"\bmarketing analyst\b",
        r"\bfinancial analyst\b.*data\b", r"\boperations analyst\b",
        r"\bdata.*reporting\b", r"\bpower bi.*analyst\b",
        r"\btableau.*analyst\b", r"\blooker.*analyst\b",
    ]),
]

# Secondary: skills-based fallback for jobs with good descriptions
SKILLS_TO_ROLE = {
    "genai-engineer":  ["rag", "langchain", "llm", "large language model",
                        "generative ai", "genai", "prompt engineering",
                        "vector database", "embeddings", "langgraph", "agents"],
    "ml-engineer":     ["pytorch", "tensorflow", "deep learning", "neural network",
                        "computer vision", "object detection", "nlp", "bert", "transformers"],
    "data-engineer":   ["apache spark", "apache kafka", "apache airflow", "dbt",
                        "databricks", "snowflake", "data pipeline", "etl", "elt",
                        "data warehouse", "data lake", "flink", "hive"],
    "data-scientist":  ["scikit-learn", "sklearn", "xgboost", "lightgbm",
                        "feature engineering", "model training", "a/b testing",
                        "statistics", "hypothesis testing", "regression", "classification"],
    "data-analyst":    ["power bi", "tableau", "looker", "excel", "sql",
                        "reporting", "dashboard", "business intelligence"],
    "mlops-engineer":  ["mlflow", "kubeflow", "mlops", "model monitoring",
                        "model deployment", "kubernetes", "ci/cd", "terraform"],
}

def classify_by_title(title: str) -> str | None:
    t = title.lower().strip()
    for role, patterns in ROLE_RULES:
        for pat in patterns:
            if re.search(pat, t):
                return role
    return None

def classify_by_skills(skills_extracted: str, description: str) -> str | None:
    text = (skills_extracted + " " + description).lower()
    # Count matches per role
    scores = {}
    for role, keywords in SKILLS_TO_ROLE.items():
        score = sum(1 for kw in keywords if kw in text)
        if score > 0:
            scores[role] = score
    if not scores:
        return None
    return max(scores, key=scores.get)

def main():
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            break
    else:
        print("[ERROR] No parquet found.")
        return

    df = pd.read_parquet(p)
    print(f"[FixRole] {len(df)} total jobs")

    before_other = (df["role_family"] == "other").sum()
    print(f"[FixRole] 'other' before: {before_other}")

    fixed_title  = 0
    fixed_skills = 0

    for idx, row in df.iterrows():
        if row.get("role_family", "other") != "other":
            continue

        title = str(row.get("title", "") or "")
        desc  = str(row.get("description_clean", "") or "")
        skills = str(row.get("skills_extracted", "") or "")

        # 1. Try title classification
        role = classify_by_title(title)
        if role:
            df.at[idx, "role_family"] = role
            fixed_title += 1
            continue

        # 2. Try skills + description fallback
        role = classify_by_skills(skills, desc)
        if role:
            df.at[idx, "role_family"] = role
            fixed_skills += 1

    after_other = (df["role_family"] == "other").sum()

    print(f"[FixRole] Fixed via title:  {fixed_title}")
    print(f"[FixRole] Fixed via skills: {fixed_skills}")
    print(f"[FixRole] 'other' after:    {after_other} (was {before_other})")

    # Save
    df.to_parquet(p, index=False)
    df.to_csv(p.with_suffix(".csv"), index=False)
    print(f"[FixRole] Saved → {p.name}")

    # Distribution after
    real = df[~df["is_duplicate"] & (df["source"] != "sample")]
    print(f"\n── Role family distribution (real jobs) ─────────────")
    for role, cnt in real["role_family"].value_counts().items():
        print(f"  {role:<20} {cnt:>4} ({cnt/len(real)*100:.0f}%)")

    print(f"\nNext: python job-market\\src\\analyze\\generate_report.py")

if __name__ == "__main__":
    main()
