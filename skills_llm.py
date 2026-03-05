"""
skills_llm.py
Step 5.2: LLM-based structured extraction of skills, role family, seniority,
responsibilities, and requirements.

Uses OpenAI API (gpt-4o-mini by default — cheap and fast enough).
Results are cached to avoid re-running expensively.

Usage:
    export OPENAI_API_KEY=sk-...
    python skills_llm.py
    python skills_llm.py --input data/processed/jobs.parquet --limit 100
"""

import argparse
import json
import os
import time
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI
from tqdm import tqdm

load_dotenv()

# ── Path setup ───────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[4]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
CACHE_DIR = PROCESSED_DIR / "llm_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# ── OpenAI client ─────────────────────────────────────────────────────────────
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
MODEL = "gpt-4o-mini"   # cheap + fast; swap for gpt-4o for higher quality


# ── Prompt ────────────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are an expert at analyzing tech job descriptions, especially for 
AI/ML/Data roles in India. Extract structured information accurately and concisely."""

def build_prompt(title: str, description: str) -> str:
    # Truncate description to save tokens
    desc_truncated = description[:3000] if len(description) > 3000 else description
    return f"""Analyze this job posting and return a JSON object.

Job Title: {title}

Description:
{desc_truncated}

Return ONLY a valid JSON object with these exact keys:
{{
  "skills": ["list of specific tools, languages, frameworks mentioned"],
  "role_family": "one of: ml-engineer | genai-engineer | mlops-engineer | data-scientist | data-engineer | data-analyst | other",
  "seniority": "one of: fresher | junior | mid | senior | staff | unknown",
  "responsibilities": ["up to 5 key responsibility bullet points"],
  "requirements": ["up to 5 key requirement bullet points"],
  "domain": "primary domain e.g. fintech | ecommerce | healthcare | saas | logistics | other"
}}

Be precise. Only include skills explicitly mentioned. Return nothing but the JSON."""


# ── Cache helpers ─────────────────────────────────────────────────────────────
def cache_path(job_id: str) -> Path:
    return CACHE_DIR / f"{job_id}.json"

def load_cache(job_id: str) -> dict | None:
    p = cache_path(job_id)
    if p.exists():
        with open(p) as f:
            return json.load(f)
    return None

def save_cache(job_id: str, result: dict):
    with open(cache_path(job_id), "w") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)


# ── LLM call ──────────────────────────────────────────────────────────────────
def extract_with_llm(job_id: str, title: str, description: str) -> dict:
    """Call LLM to extract structured fields. Uses cache to avoid re-running."""
    cached = load_cache(job_id)
    if cached:
        return cached

    prompt = build_prompt(title, description)
    empty = {"skills": [], "role_family": "other", "seniority": "unknown",
             "responsibilities": [], "requirements": [], "domain": "other"}

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            max_tokens=800,
        )
        raw = response.choices[0].message.content.strip()
        # Strip markdown code fences if present
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)
        # Validate keys
        for key in empty:
            if key not in result:
                result[key] = empty[key]
        save_cache(job_id, result)
        return result
    except json.JSONDecodeError as e:
        print(f"  [WARN] JSON parse error for {job_id}: {e}")
        return empty
    except Exception as e:
        print(f"  [ERROR] LLM call failed for {job_id}: {e}")
        time.sleep(5)
        return empty


# ── Pipeline ──────────────────────────────────────────────────────────────────
def run(input_path: Path, limit: int = None) -> pd.DataFrame:
    print(f"[Skills LLM] Reading {input_path}")
    df = pd.read_parquet(input_path)

    # Only process non-duplicates with descriptions
    mask = (~df["is_duplicate"]) & (df["description_clean"].str.len() > 50)
    subset = df[mask].copy()
    if limit:
        subset = subset.head(limit)

    print(f"[Skills LLM] Processing {len(subset)} jobs (using cache where available)")
    print(f"[Skills LLM] Model: {MODEL} | Cache dir: {CACHE_DIR}")

    results = []
    for _, row in tqdm(subset.iterrows(), total=len(subset), desc="LLM extraction"):
        time.sleep(0.3)  # gentle rate limiting
        result = extract_with_llm(
            job_id=row["job_id"],
            title=row["title"],
            description=row["description_clean"],
        )
        results.append({
            "job_id": row["job_id"],
            "skills_llm": json.dumps(result.get("skills", [])),
            "role_family_llm": result.get("role_family", "other"),
            "seniority_llm": result.get("seniority", "unknown"),
            "responsibilities": json.dumps(result.get("responsibilities", [])),
            "requirements": json.dumps(result.get("requirements", [])),
            "domain": result.get("domain", "other"),
        })

    results_df = pd.DataFrame(results)

    # Merge back into main df
    df = df.merge(results_df, on="job_id", how="left")

    # Use LLM values as override where available (fallback to baseline)
    df["role_family"] = df["role_family_llm"].fillna(df["role_family"])
    df["seniority"] = df["seniority_llm"].fillna(df["seniority"])

    out_path = input_path.parent / "jobs_enriched.parquet"
    df.to_parquet(out_path, index=False)
    df.to_csv(out_path.with_suffix(".csv"), index=False)
    print(f"[Skills LLM] Saved enriched data → {out_path}")

    # Cache summary
    cached_count = sum(1 for r in results if load_cache(r["job_id"]) is not None)
    print(f"[Skills LLM] {cached_count}/{len(results)} results served from cache")
    return df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(PROCESSED_DIR / "jobs_with_skills.parquet"))
    parser.add_argument("--limit", type=int, default=None, help="Limit rows for testing")
    args = parser.parse_args()

    if not os.getenv("OPENAI_API_KEY"):
        print("[ERROR] OPENAI_API_KEY not set. Create a .env file with OPENAI_API_KEY=sk-...")
        return

    run(Path(args.input), limit=args.limit)


if __name__ == "__main__":
    main()
