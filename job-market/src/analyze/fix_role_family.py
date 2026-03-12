"""
fix_role_family.py
Re-classifies 'other' roles and filters out non-relevant jobs.

Run after process_jobs.py:
    python job-market/src/analyze/fix_role_family.py
"""

from pathlib import Path
import json
import pandas as pd
import re

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"

# ── Roles to KEEP (AI/Data relevant) ─────────────────────────────────────────
RELEVANT_PATTERNS = re.compile(
    r"data\s*engineer|data\s*scientist|data\s*analyst|data\s*architect|"
    r"machine\s*learning|ml\s*engineer|mlops|ai\s*engineer|ai\s*developer|"
    r"ai\s*architect|artificial\s*intelligence|deep\s*learning|"
    r"genai|gen\s*ai|generative\s*ai|llm|large\s*language|"
    r"nlp|natural\s*language|computer\s*vision|"
    r"analytics\s*engineer|business\s*intel|bi\s*engineer|bi\s*developer|"
    r"data\s*platform|data\s*infra|data\s*ops|dataops|"
    r"research\s*scientist|applied\s*scientist|research\s*engineer|"
    r"quantitative|quant\s*analyst|risk\s*analyst|"
    r"python\s*developer|spark\s*engineer|kafka\s*engineer|"
    r"database\s*engineer|etl|dbt\s*engineer|"
    r"senior\s*analyst|lead\s*analyst|principal\s*analyst|"
    r"statistician|econometrician",
    re.I
)

# ── Roles to EXCLUDE (not AI/data relevant) ───────────────────────────────────
EXCLUDE_PATTERNS = re.compile(
    r"software\s*engineer|software\s*developer|fullstack|full\s*stack|"
    r"frontend|front\s*end|backend|back\s*end|mobile\s*developer|"
    r"ios\s*developer|android\s*developer|devops\s*engineer|"
    r"site\s*reliability|cloud\s*engineer|network\s*engineer|"
    r"security\s*engineer|cybersecurity|product\s*manager|"
    r"project\s*manager|program\s*manager|engineering\s*manager|"
    r"technical\s*lead|tech\s*lead|delivery\s*manager|"
    r"scrum\s*master|agile\s*coach|"
    r"process\s*manager|associate\s*process|subject\s*matter\s*expert|"
    r"java\s*developer|\.net\s*developer|php\s*developer|"
    r"react\s*developer|angular\s*developer|node\s*developer|"
    r"qa\s*engineer|test\s*engineer|automation\s*engineer|"
    r"technical\s*writer|"
    r"sales\s*engineer|pre\s*sales|customer\s*success|"
    r"recruiter|hr\s*manager",
    re.I
)

# ── Title → role_family mapping ───────────────────────────────────────────────
TITLE_PATTERNS = [
    # GenAI / LLM
    (r"gen[\s\-]?ai|generative\s*ai|llm|large\s*language\s*model|"
     r"ai\s*engineer|ai\s*developer|artificial\s*intelligence\s*engineer|"
     r"conversational\s*ai|prompt\s*engineer|foundation\s*model",      "genai-engineer"),

    # MLOps
    (r"mlops|ml\s*ops|ml\s*platform|ml\s*infra|model\s*ops|"
     r"ai\s*platform\s*engineer|feature\s*store",                       "mlops-engineer"),

    # ML Engineer
    (r"machine\s*learning\s*engineer|ml\s*engineer|deep\s*learning\s*engineer|"
     r"ai\s*architect|research\s*engineer|applied\s*scientist|"
     r"research\s*scientist|computer\s*vision\s*engineer|nlp\s*engineer",  "ml-engineer"),

    # Data Scientist
    (r"data\s*scientist|quantitative\s*analyst|quant\s*researcher|"
     r"statistician|econometrician|risk\s*scientist|decision\s*scientist", "data-scientist"),

    # Data Engineer
    (r"data\s*engineer|data\s*architect|data\s*platform\s*engineer|"
     r"data\s*infra|dataops|data\s*ops|etl\s*developer|etl\s*engineer|"
     r"dbt\s*engineer|analytics\s*engineer|spark\s*engineer|"
     r"kafka\s*engineer|pipeline\s*engineer|database\s*engineer",          "data-engineer"),

    # Data Analyst
    (r"data\s*analyst|business\s*intelligence\s*engineer|bi\s*engineer|"
     r"bi\s*developer|business\s*intel|senior\s*analyst|lead\s*analyst|"
     r"principal\s*analyst|analytics\s*analyst|reporting\s*analyst|"
     r"insights\s*analyst|product\s*analyst|marketing\s*analyst|"
     r"operations\s*analyst|(?<!\w)analyst(?!\w)",                         "data-analyst"),
]

COMPILED_PATTERNS = [(re.compile(p, re.I), role) for p, role in TITLE_PATTERNS]


def classify_by_title(title: str) -> str | None:
    for pattern, role in COMPILED_PATTERNS:
        if pattern.search(title):
            return role
    return None


def classify_by_skills(skills_json: str) -> str | None:
    try:
        skills = [s.lower() for s in json.loads(skills_json)]
    except Exception:
        return None

    scores = {
        "data-engineer":    0,
        "data-analyst":     0,
        "ml-engineer":      0,
        "data-scientist":   0,
        "genai-engineer":   0,
        "mlops-engineer":   0,
    }

    skill_map = {
        "data-engineer":  ["spark", "kafka", "airflow", "hadoop", "hive", "etl",
                           "data pipeline", "databricks", "dbt", "snowflake",
                           "data warehouse", "redshift", "bigquery"],
        "data-analyst":   ["tableau", "power bi", "excel", "looker", "metabase",
                           "reporting", "dashboard"],
        "ml-engineer":    ["pytorch", "tensorflow", "keras", "scikit-learn",
                           "model deployment", "deep learning", "neural network",
                           "computer vision", "nlp", "transformers"],
        "data-scientist": ["statistics", "hypothesis testing", "r language",
                           "machine learning", "feature engineering", "xgboost",
                           "random forest", "regression", "clustering"],
        "genai-engineer": ["langchain", "llm", "rag", "openai", "hugging face",
                           "vector database", "prompt engineering", "fine-tuning",
                           "embeddings"],
        "mlops-engineer": ["mlflow", "kubeflow", "seldon", "bentoml", "ray",
                           "model monitoring", "feature store", "model registry",
                           "kubernetes", "docker"],
    }

    for role, keywords in skill_map.items():
        for kw in keywords:
            if any(kw in s for s in skills):
                scores[role] += 1

    best_role  = max(scores, key=scores.get)
    best_score = scores[best_role]
    return best_role if best_score >= 2 else None


def main():
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            break
    else:
        print("[ERROR] No parquet found")
        return

    df = pd.read_parquet(p)
    total_before = len(df)
    print(f"[FixRole] {total_before} total jobs loaded")

    other_mask = df["role_family"] == "other"
    print(f"[FixRole] 'other' before: {other_mask.sum()}")

    # Step 1: Remove non-relevant 'other' jobs
    def is_relevant(title: str) -> bool:
        if not title or not title.strip():
            return False
        if EXCLUDE_PATTERNS.search(title):
            return False
        if RELEVANT_PATTERNS.search(title):
            return True
        return False

    irrelevant_mask = other_mask & ~df["title"].apply(is_relevant)
    df = df[~irrelevant_mask].copy()
    removed = irrelevant_mask.sum()
    print(f"[FixRole] Removed {removed} non-relevant 'other' jobs")

    # Step 2: Reclassify remaining 'other' by title
    still_other = df["role_family"] == "other"
    fixed_title = 0
    for idx, row in df[still_other].iterrows():
        role = classify_by_title(str(row.get("title", "") or ""))
        if role:
            df.at[idx, "role_family"] = role
            fixed_title += 1
    print(f"[FixRole] Fixed via title:  {fixed_title}")

    # Step 3: Reclassify remaining 'other' by skills
    still_other = df["role_family"] == "other"
    fixed_skills = 0
    for idx, row in df[still_other].iterrows():
        skills_json = str(row.get("skills_extracted", "[]") or "[]")
        role = classify_by_skills(skills_json)
        if role:
            df.at[idx, "role_family"] = role
            fixed_skills += 1
    print(f"[FixRole] Fixed via skills: {fixed_skills}")

    other_after = (df["role_family"] == "other").sum()
    print(f"[FixRole] 'other' after:    {other_after}")
    print(f"[FixRole] Total jobs after filtering: {len(df)} (removed {total_before - len(df)})")

    df.to_parquet(p, index=False)
    df.to_csv(p.with_suffix(".csv"), index=False)
    print(f"[FixRole] Saved → {p.name}")

    real = df[~df["is_duplicate"] & (df["source"] != "sample")]
    print("\n── Role family distribution (real jobs) ─────────────")
    role_counts = real["role_family"].value_counts()
    for role, count in role_counts.items():
        pct = round(count / len(real) * 100)
        print(f"  {role:<25} {count:>5} ({pct}%)")


if __name__ == "__main__":
    main()
