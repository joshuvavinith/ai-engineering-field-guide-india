"""
llm_extract.py
LLM extraction pipeline — supports Groq, Gemini, or any OpenAI-compatible API.
Processes jobs and Reddit/HN data through structured extraction.

Extracts:
1. Skills + responsibilities + use-cases in ONE request per job (combined mode)
2. Interview question classification from Reddit/HN

Usage:
    python job-market/src/analyze/llm_extract.py --mode combined   ← 1 req per job
    python job-market/src/analyze/llm_extract.py --mode skills
    python job-market/src/analyze/llm_extract.py --mode responsibilities
    python job-market/src/analyze/llm_extract.py --mode usecases
    python job-market/src/analyze/llm_extract.py --mode interview
    python job-market/src/analyze/llm_extract.py --mode all

    python job-market/src/analyze/llm_extract.py --mode combined --limit 5  # test

Setup (Groq):
    pip install groq
    Add GROQ_API_KEY=your_key_here to .env file

Setup (Gemini):
    pip install google-genai
    Add GEMINI_API_KEY=your_key_here to .env file
"""

import json
import os
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd

# ── Load .env ─────────────────────────────────────────────────────────────────
def load_env():
    env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

load_env()

# ── Provider detection ────────────────────────────────────────────────────────
PROVIDER = "groq" if os.environ.get("GROQ_API_KEY") else "gemini"

if PROVIDER == "groq":
    try:
        from groq import Groq
        CLIENT_AVAILABLE = True
    except ImportError:
        CLIENT_AVAILABLE = False
        print("[WARN] groq not installed. Run: pip install groq")
else:
    try:
        from google import genai
        from google.genai import types
        CLIENT_AVAILABLE = True
    except ImportError:
        CLIENT_AVAILABLE = False
        print("[WARN] google-genai not installed. Run: pip install google-genai")

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"
LLM_DIR    = REPO_ROOT / "data" / "processed" / "llm_extracts"
LLM_DIR.mkdir(parents=True, exist_ok=True)

# ── Config ────────────────────────────────────────────────────────────────────
REQUEST_DELAY = 12      # seconds between requests
PROVIDER     = "groq"
MODEL_NAME    = "llama-3.1-8b-instant"   # Groq: 14,400 RPD free tier

# ── Client setup ──────────────────────────────────────────────────────────────
def get_client():
    if PROVIDER == "groq":
        api_key = os.environ.get("GROQ_API_KEY", "")
        if not api_key:
            raise ValueError("GROQ_API_KEY not found in .env")
        return Groq(api_key=api_key)
    else:
        api_key = os.environ.get("GEMINI_API_KEY", "")
        if not api_key:
            raise ValueError("GEMINI_API_KEY not found in .env")
        return genai.Client(api_key=api_key)


def call_llm(client, prompt: str) -> dict | list | None:
    """Call LLM — fails fast, no retries (preserve RPD quota)."""
    try:
        if PROVIDER == "groq":
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=900,
                response_format={"type": "json_object"},
            )
            text = response.choices[0].message.content.strip()
        else:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.1,
                    response_mime_type="application/json",
                )
            )
            text = response.text.strip()

        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
        return json.loads(text)

    except json.JSONDecodeError as e:
        print(f"✗ (JSON error: {e})")
        return None
    except Exception as e:
        err = str(e)
        if "429" in err or "rate" in err.lower() or "quota" in err.lower():
            import re as re2
            match = re2.search(r"try again in ([\d.]+)s", err, re2.I)
            wait = float(match.group(1)) + 1 if match else 30
            print(f"✗ (429 — waiting {wait:.1f}s)")
            time.sleep(wait)
        else:
            print(f"✗ ({type(e).__name__}: {str(e)[:60]})")
        return None


# ── Throttled caller ──────────────────────────────────────────────────────────
def make_throttled_caller(client):
    _last_request_time = [0.0]

    def throttled_call(prompt):
        elapsed = time.time() - _last_request_time[0]
        gap = REQUEST_DELAY - elapsed
        if gap > 0:
            time.sleep(gap)
        result = call_llm(client, prompt)
        _last_request_time[0] = time.time()
        return result

    return throttled_call


# ── Prompts ───────────────────────────────────────────────────────────────────

COMBINED_PROMPT = """Extract structured data from this India AI/Data job posting. Return ONLY valid JSON.

Job Title: {title}
Company: {company}
Job Description:
{description}

Rules:
- Use ONLY these exact values for categorical fields
- Never use null — use empty array [] or "unknown" instead
- Extract only what is explicitly stated or strongly implied

Return this exact JSON structure:
{{
  "skills": {{
    "programming_languages": ["Python", "SQL", "Scala", "R", "Java"],
    "frameworks_libraries": ["PyTorch", "TensorFlow", "Spark", "Airflow", "LangChain", "dbt"],
    "cloud_platforms": ["AWS", "Azure", "GCP"],
    "data_tools": ["Kafka", "Snowflake", "Databricks", "Redshift", "BigQuery", "Hive"],
    "ml_concepts": ["RAG", "fine-tuning", "feature engineering", "A/B testing", "MLOps"],
    "required_skills": ["list exactly as written in JD"],
    "seniority_inferred": "one of: fresher/junior/mid/senior/staff"
  }},
  "responsibilities": {{
    "core_responsibilities": ["verb-first phrases, max 5"],
    "ownership_scope": "single phrase e.g. ML pipelines in production",
    "complexity": "one of: low/medium/high",
    "summary": "one sentence max 20 words"
  }},
  "usecase": {{
    "primary_use_case": "specific e.g. fraud detection, demand forecasting, RAG chatbot",
    "use_case_category": "one of: fraud/risk, recommendations, forecasting, nlp/search, computer-vision, genai/llm, analytics/reporting, data-platform, mlops, other",
    "domain": "one of: fintech, ecommerce, food-delivery, healthcare, edtech, enterprise, saas, other",
    "ai_ml_intensity": "one of: low/medium/high"
  }}
}}"""


SKILLS_PROMPT = """You are an expert at extracting technical skills from job descriptions for AI/Data roles in India.

Extract ALL skills, tools, and technologies mentioned in this job description.
Be comprehensive — include things implied by context, not just explicitly listed.

Job Title: {title}
Job Description:
{description}

Return a JSON object with these exact keys:
{{
  "required_skills": ["list of must-have skills"],
  "preferred_skills": ["list of nice-to-have skills"],
  "programming_languages": ["e.g. Python, SQL, Java, Scala"],
  "frameworks_libraries": ["e.g. PyTorch, TensorFlow, Pandas, Spark"],
  "cloud_platforms": ["e.g. AWS, Azure, GCP"],
  "data_tools": ["e.g. Airflow, Kafka, dbt, Databricks, Snowflake"],
  "ml_concepts": ["e.g. RAG, fine-tuning, feature engineering, A/B testing"],
  "soft_skills": ["e.g. communication, problem-solving"],
  "experience_years": "extracted experience requirement as string or null",
  "seniority_inferred": "fresher/junior/mid/senior/staff based on requirements"
}}

Return only valid JSON, no explanation."""


RESPONSIBILITIES_PROMPT = """You are an expert at analyzing job descriptions for AI/Data engineering roles in India.

Extract and cluster the responsibilities from this job description into clear categories.

Job Title: {title}
Role Family: {role_family}
Job Description:
{description}

Return a JSON object:
{{
  "core_responsibilities": ["3-5 main day-to-day tasks"],
  "technical_responsibilities": ["specific technical work"],
  "collaboration_responsibilities": ["cross-team work, stakeholder interaction"],
  "ownership_scope": "what does this person own? (e.g. 'data pipelines', 'ML models in production')",
  "impact_level": "individual/team/org/company",
  "complexity": "low/medium/high",
  "summary": "one sentence describing what this role actually does"
}}

Return only valid JSON, no explanation."""


USECASES_PROMPT = """You are an expert at identifying AI/ML/data use cases from job descriptions for India tech companies.

Analyze this job description and identify what real-world problems/use cases this role works on.

Job Title: {title}
Company: {company}
Job Description:
{description}

Return a JSON object:
{{
  "primary_use_case": "main problem being solved (e.g. 'fraud detection', 'recommendation engine', 'demand forecasting')",
  "use_case_category": "one of: fraud/risk, recommendations, forecasting, nlp/search, computer-vision, genai/llm, analytics/reporting, data-platform, mlops, other",
  "domain": "one of: fintech, ecommerce, food-delivery, healthcare, edtech, enterprise, saas, other",
  "ai_ml_intensity": "low/medium/high (how much actual AI/ML vs just data work)",
  "india_specific": true or false,
  "use_case_tags": ["3-5 specific tags like 'real-time', 'large-scale', 'indic-language'"]
}}

Return only valid JSON, no explanation."""


INTERVIEW_CLASSIFICATION_PROMPT = """You are an expert at classifying interview-related content for AI/Data engineering roles in India.

Analyze this Reddit/HackerNews post or comment and extract interview intelligence.

Source: {source}
Title: {title}
Content:
{body}

Return a JSON object:
{{
  "is_interview_experience": true or false,
  "company_mentioned": "company name or null",
  "role_mentioned": "role title or null",
  "seniority_mentioned": "fresher/junior/mid/senior or null",
  "interview_stages": ["list of stages mentioned e.g. online test, system design, HR"],
  "question_types": ["DSA, SQL, ML theory, system design, case study, behavioral"],
  "topics_covered": ["specific topics e.g. window functions, Kafka internals, transformer architecture"],
  "outcome": "offer/rejected/ongoing/unknown",
  "difficulty": "easy/medium/hard/unknown",
  "sentiment": "positive/negative/neutral",
  "key_insight": "one sentence summary of most useful insight or null",
  "india_specific": true or false
}}

Return only valid JSON, no explanation."""


# ── Mode: Combined (1 request per job) ───────────────────────────────────────
def run_combined(df: pd.DataFrame, client, limit: int = None) -> pd.DataFrame:
    """Extract skills + responsibilities + use-cases in ONE request per job."""
    needs = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (
            (df["llm_skills"].fillna("{}") == "{}") |
            (df["llm_skills"].fillna("{}") == '{"_failed": true}')
        )
    ].copy()

    if limit:
        needs = needs.head(limit)

    total = len(needs)
    print(f"[Combined] Processing {total} jobs (1 request per job)")
    print(f"[Combined] Model: {MODEL_NAME} | Delay: {REQUEST_DELAY}s")
    print(f"[Combined] Est. time: ~{round(total * REQUEST_DELAY / 3600, 1)} hours")
    print()

    throttled_call = make_throttled_caller(client)
    failed = []
    saved_every = 50  # auto-save every N jobs

    for i, (idx, row) in enumerate(needs.iterrows()):
        title   = str(row.get("title", "") or "")
        company = str(row.get("company", "") or "")
        desc    = str(row.get("description_clean", "") or "")[:3000]

        print(f"  [{i+1}/{total}] {title[:45]}...", end=" ", flush=True)

        try:
            prompt = COMBINED_PROMPT.format(
                title=title, company=company, description=desc
            )
            result = throttled_call(prompt)
        except Exception as e:
            print(f"✗ (prompt error: {e})")
            failed.append(idx)
            continue

        if result and isinstance(result, dict):
            # Safe extraction with fallbacks
            skills  = result.get("skills")  or {}
            resp    = result.get("responsibilities") or {}
            usecase = result.get("usecase") or {}

            # Validate types — LLM sometimes returns strings instead of lists
            def safe_list(val):
                if isinstance(val, list): return val
                if isinstance(val, str):  return [val] if val else []
                return []

            all_skills = list(dict.fromkeys(
                safe_list(skills.get("required_skills")) +
                safe_list(skills.get("programming_languages")) +
                safe_list(skills.get("frameworks_libraries")) +
                safe_list(skills.get("cloud_platforms")) +
                safe_list(skills.get("data_tools")) +
                safe_list(skills.get("ml_concepts"))
            ))
            # Remove empty strings
            all_skills = [s for s in all_skills if s and s.strip()]

            df.at[idx, "skills_extracted"]     = json.dumps(all_skills)
            df.at[idx, "llm_skills"]           = json.dumps(skills)
            df.at[idx, "llm_responsibilities"] = json.dumps(resp)
            df.at[idx, "llm_usecases"]         = json.dumps(usecase)

            # Fix seniority if unknown
            inferred = str(skills.get("seniority_inferred") or "").lower().strip()
            if inferred and inferred in ["fresher","junior","mid","senior","staff"]:
                if str(row.get("seniority","")) == "unknown":
                    df.at[idx, "seniority"] = inferred

            uc = str(usecase.get("primary_use_case") or "?")[:25]
            print(f"✓ ({len(all_skills)} skills | {uc})")
        else:
            failed.append(idx)
            df.at[idx, "llm_skills"] = '{"_failed": true}'
            print("✗ failed")

            # Auto-stop after 10 consecutive failures (quota exhausted)
            if len(failed) >= 20:
                last_20 = list(failed)[-20:]
                if len(set(last_20)) == 20:
                    print(f"\n[Combined] 20 consecutive failures — quota likely exhausted. Stopping.")
                    print(f"[Combined] Re-run tomorrow to process remaining {total - i - 1} jobs.")
                    # Save checkpoint before stopping
                    p = PROCESSED / "jobs_with_skills.parquet"
                    df.to_parquet(p, index=False)
                    break

        # Auto-save checkpoint every N jobs
        if (i + 1) % saved_every == 0:
            p = PROCESSED / "jobs_with_skills.parquet"
            df.to_parquet(p, index=False)
            print(f"  [Checkpoint] Saved at job {i+1}/{total}")

    if failed:
        print(f"\n[Combined] {len(failed)} failed — marked with _failed flag")
        print(f"[Combined] To retry failed: change '{{\"_failed\": true}}' filter in script")

    return df


# ── Mode: Skills only ─────────────────────────────────────────────────────────
def run_skills_extraction(df: pd.DataFrame, client, limit: int = None) -> pd.DataFrame:
    needs = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (df["llm_skills"].fillna("{}") == "{}")
    ].copy()

    if limit:
        needs = needs.head(limit)

    total = len(needs)
    print(f"[Skills] Processing {total} jobs...")

    throttled_call = make_throttled_caller(client)
    failed = []

    for i, (idx, row) in enumerate(needs.iterrows()):
        title = str(row.get("title", "") or "")
        desc  = str(row.get("description_clean", "") or "")[:3000]

        print(f"  [{i+1}/{total}] {title[:50]}...", end=" ", flush=True)

        prompt = SKILLS_PROMPT.format(title=title, description=desc)
        result = throttled_call(prompt)

        if result:
            all_skills = list(dict.fromkeys(
                result.get("required_skills", []) +
                result.get("preferred_skills", []) +
                result.get("programming_languages", []) +
                result.get("frameworks_libraries", []) +
                result.get("cloud_platforms", []) +
                result.get("data_tools", []) +
                result.get("ml_concepts", [])
            ))
            df.at[idx, "skills_extracted"] = json.dumps(all_skills)
            df.at[idx, "llm_skills"]       = json.dumps(result)
            print(f"✓ ({len(all_skills)} skills)")
        else:
            failed.append(idx)

    if failed:
        print(f"\n[Skills] {len(failed)} failed — re-run to retry")
    return df


# ── Mode: Responsibilities ────────────────────────────────────────────────────
def run_responsibilities(df: pd.DataFrame, client, limit: int = None) -> pd.DataFrame:
    needs = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (df["llm_responsibilities"].fillna("{}") == "{}")
    ].copy()

    if limit:
        needs = needs.head(limit)

    total = len(needs)
    print(f"[Responsibilities] Processing {total} jobs...")

    throttled_call = make_throttled_caller(client)

    for i, (idx, row) in enumerate(needs.iterrows()):
        title       = str(row.get("title", "") or "")
        role_family = str(row.get("role_family", "") or "")
        desc        = str(row.get("description_clean", "") or "")[:3000]

        print(f"  [{i+1}/{total}] {title[:50]}...", end=" ", flush=True)

        prompt = RESPONSIBILITIES_PROMPT.format(
            title=title, role_family=role_family, description=desc
        )
        result = throttled_call(prompt)

        if result:
            df.at[idx, "llm_responsibilities"] = json.dumps(result)
            print(f"✓ ({result.get('complexity', '?')} complexity)")
        else:
            df.at[idx, "llm_responsibilities"] = "{}"
            print("✗ failed")

    return df


# ── Mode: Use cases ───────────────────────────────────────────────────────────
def run_usecases(df: pd.DataFrame, client, limit: int = None) -> pd.DataFrame:
    needs = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (df["llm_usecases"].fillna("{}") == "{}")
    ].copy()

    if limit:
        needs = needs.head(limit)

    total = len(needs)
    print(f"[UseCases] Processing {total} jobs...")

    throttled_call = make_throttled_caller(client)

    for i, (idx, row) in enumerate(needs.iterrows()):
        title   = str(row.get("title", "") or "")
        company = str(row.get("company", "") or "")
        desc    = str(row.get("description_clean", "") or "")[:3000]

        print(f"  [{i+1}/{total}] {company} — {title[:40]}...", end=" ", flush=True)

        prompt = USECASES_PROMPT.format(
            title=title, company=company, description=desc
        )
        result = throttled_call(prompt)

        if result:
            df.at[idx, "llm_usecases"] = json.dumps(result)
            print(f"✓ ({result.get('primary_use_case', '?')})")
        else:
            df.at[idx, "llm_usecases"] = "{}"
            print("✗ failed")

    return df


# ── Mode: Interview classification ───────────────────────────────────────────
def run_interview_classification(client, limit: int = None):
    out_file = LLM_DIR / f"interview_classified_{date.today()}.jsonl"

    sources = []
    for src in ["reddit", "hackernews"]:
        src_dir = REPO_ROOT / "data" / "raw" / src
        for f in src_dir.glob("*.jsonl"):
            with open(f, encoding="utf-8") as fp:
                for line in fp:
                    try:
                        item = json.loads(line)
                        item["_src"] = src
                        sources.append(item)
                    except Exception:
                        continue

    print(f"[Interview] Loaded {len(sources)} Reddit/HN items")

    INTERVIEW_RE = re.compile(
        r"interview|hiring|offer|rejected|salary|lpa|rounds|assessment|"
        r"take.?home|onsite|screen|leetcode|hackerrank|system design",
        re.I
    )
    candidates = [
        s for s in sources
        if INTERVIEW_RE.search(s.get("title", "") + " " + s.get("body", ""))
        and len(s.get("body", "")) > 80
    ]

    if limit:
        candidates = candidates[:limit]

    print(f"[Interview] {len(candidates)} interview-relevant items to classify")

    throttled_call = make_throttled_caller(client)
    results = []

    for i, item in enumerate(candidates):
        title  = item.get("title", "") or ""
        body   = item.get("body", "")[:2000]
        source = item.get("source", item.get("_src", ""))

        print(f"  [{i+1}/{len(candidates)}] {source} | {(title or body)[:50]}...", end=" ")

        prompt = INTERVIEW_CLASSIFICATION_PROMPT.format(
            source=source, title=title, body=body
        )
        result = throttled_call(prompt)

        if result and result.get("is_interview_experience"):
            output = {
                "original_id":    item.get("id", ""),
                "source":         source,
                "url":            item.get("url", ""),
                "title":          title,
                "body_snippet":   body[:500],
                "created_date":   item.get("created_date", ""),
                "llm_extract":    result,
                "processed_date": str(date.today()),
            }
            results.append(output)
            print(f"✓ {result.get('company_mentioned', '?')} | {result.get('outcome', '?')}")
        else:
            print("✗ not interview experience")

    with open(out_file, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\n[Interview] {len(results)} classified → {out_file.name}")
    export_interview_md(results)
    return results


def export_interview_md(results: list[dict]):
    out = REPO_ROOT / "interview" / "data" / "research-exports" / f"llm-classified-interviews-{date.today()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)

    by_company = {}
    for r in results:
        company = r["llm_extract"].get("company_mentioned") or "Unknown"
        by_company.setdefault(company, []).append(r)

    lines = [
        "# LLM-Classified Interview Experiences — India AI/Data",
        "",
        f"Classified {date.today()}.",
        f"Total: {len(results)} | Companies: {len(by_company)}",
        "", "---", "",
    ]

    for company, items in sorted(by_company.items(), key=lambda x: -len(x[1])):
        lines += [f"## {company} ({len(items)} experiences)", ""]
        for item in items:
            ex = item["llm_extract"]
            lines += [
                f"### {ex.get('role_mentioned', 'Role unknown')} — {ex.get('outcome', '?').upper()}",
                f"**Source:** {item['source']} | **URL:** {item['url']}",
                f"**Stages:** {', '.join(ex.get('interview_stages', []) or ['unknown'])}",
                f"**Questions:** {', '.join(ex.get('question_types', []) or ['unknown'])}",
                f"**Difficulty:** {ex.get('difficulty', '?')} | **Sentiment:** {ex.get('sentiment', '?')}",
                "",
            ]
            if ex.get("key_insight"):
                lines += [f"> 💡 {ex['key_insight']}", ""]
            lines += ["---", ""]

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"[Export] Interview MD → {out.name}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--mode",
        choices=["combined", "skills", "responsibilities", "usecases", "interview", "all"],
        default="combined"
    )
    parser.add_argument("--limit", type=int, default=None,
                        help="Limit number of items (for testing)")
    args = parser.parse_args()

    if not CLIENT_AVAILABLE:
        print(f"Install: pip install {'groq' if PROVIDER == 'groq' else 'google-genai'}")
        return

    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            df = pd.read_parquet(p)
            break
    else:
        print("[ERROR] No processed parquet found.")
        return

    df = df[~df["is_duplicate"] & (df["source"] != "sample")].copy()

    for col in ["llm_skills", "llm_responsibilities", "llm_usecases"]:
        if col not in df.columns:
            df[col] = "{}"

    print(f"[LLM Extract] {len(df)} real jobs loaded")
    print(f"[LLM Extract] Provider: {PROVIDER.upper()} | Model: {MODEL_NAME}")
    print(f"[LLM Extract] Mode: {args.mode} | Delay: {REQUEST_DELAY}s")
    if args.limit:
        print(f"[LLM Extract] Limit: {args.limit} items")
    print()

    client = get_client()

    if args.mode == "combined":
        print("── Combined Extraction (skills + responsibilities + usecases) ──")
        df = run_combined(df, client, limit=args.limit)
        df.to_parquet(p, index=False)
        df.to_csv(p.with_suffix(".csv"), index=False)
        print(f"\nSaved → {p.name}")

    elif args.mode == "all":
        print("── Combined Extraction ─────────────────────────────────────────")
        df = run_combined(df, client, limit=args.limit)
        df.to_parquet(p, index=False)
        print("\n── Interview Classification ─────────────────────────────────────")
        run_interview_classification(client, limit=args.limit)
        df.to_parquet(p, index=False)
        df.to_csv(p.with_suffix(".csv"), index=False)

    else:
        if args.mode == "skills":
            df = run_skills_extraction(df, client, limit=args.limit)
        elif args.mode == "responsibilities":
            df = run_responsibilities(df, client, limit=args.limit)
        elif args.mode == "usecases":
            df = run_usecases(df, client, limit=args.limit)
        elif args.mode == "interview":
            run_interview_classification(client, limit=args.limit)
        df.to_parquet(p, index=False)
        df.to_csv(p.with_suffix(".csv"), index=False)
        print(f"Saved → {p.name}")

    print(f"\n── DONE ────────────────────────────────────────────────")
    print(f"  LLM extracts → data/processed/llm_extracts/")
    print(f"  Updated parquet → data/processed/{p.name}")


if __name__ == "__main__":
    main()
