"""
llm_extract.py
Core LLM extraction pipeline using Groq API (free tier).
Processes jobs, Reddit/HN data through structured extraction.

Extracts:
1. Skills from JD text (smarter than regex)
2. Responsibilities clustering
3. Use-case tagging
4. Interview question classification from Reddit/HN

Usage:
    python job-market/src/analyze/llm_extract.py --mode skills
    python job-market/src/analyze/llm_extract.py --mode responsibilities
    python job-market/src/analyze/llm_extract.py --mode usecases
    python job-market/src/analyze/llm_extract.py --mode interview
    python job-market/src/analyze/llm_extract.py --mode all

Setup:
    pip install groq
    Add GROQ_API_KEY=your_key_here to .env file
"""

import json
import os
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd

# ── Load .env manually (no python-dotenv needed) ──────────────────────────────
def load_env():
    env_path = Path(__file__).resolve().parent.parent.parent.parent / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())

load_env()

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False
    print("[WARN] groq not installed. Run: pip install groq")

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"
LLM_DIR    = REPO_ROOT / "data" / "processed" / "llm_extracts"
LLM_DIR.mkdir(parents=True, exist_ok=True)

# ── Rate limiting — Groq free tier: 30 RPM, 14,400 RPD ───────────────────────
MODEL_NAME    = "llama-3.3-70b-versatile"
REQUEST_DELAY = 4.0   # 60s / 30 RPM = 2s minimum, 4s safe headroom


# ── Groq setup ────────────────────────────────────────────────────────────────
def get_model():
    api_key = os.environ.get("GROQ_API_KEY", "")
    if not api_key:
        raise ValueError(
            "GROQ_API_KEY not found.\n"
            "Add it to your .env file:\n"
            "  GROQ_API_KEY=your_key_here\n"
            "Get a free key at: https://console.groq.com"
        )
    return Groq(api_key=api_key)


def call_gemini(client, prompt: str) -> dict | list | None:
    """
    Call Groq LLM with one smart retry on rate limit.
    Named call_gemini to avoid changing all call sites.
    """
    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            text = response.choices[0].message.content.strip()
            return json.loads(text)

        except json.JSONDecodeError as e:
            print(f"✗ (JSONDecodeError: {e})")
            return None

        except Exception as e:
            err = str(e)
            if "429" in err or "rate_limit" in err.lower() or "rate limit" in err.lower():
                if attempt == 0:
                    # Parse retry_after from Groq's error
                    wait = 30.0
                    match = re.search(r"try again in ([\d.]+)([ms])", err)
                    if match:
                        val  = float(match.group(1))
                        unit = match.group(2)
                        wait = val if unit == "s" else val / 1000
                        wait = max(wait + 1.0, 5.0)
                    print(f"\n    [Rate limit] waiting {wait:.1f}s...", end=" ", flush=True)
                    time.sleep(wait)
                    continue
                else:
                    print(f"✗ (RateLimitError: retry exhausted)")
                    return None
            else:
                print(f"✗ ({e.__class__.__name__}: {str(e)[:80]})")
                return None

    return None


# ── Prompts ───────────────────────────────────────────────────────────────────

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
  "india_specific": true or false (is this use case particularly relevant to India market?),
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
  "is_interview_experience": true/false,
  "company_mentioned": "company name or null",
  "role_mentioned": "role title or null",
  "seniority_mentioned": "fresher/junior/mid/senior or null",
  "interview_stages": ["list of stages mentioned e.g. 'online test', 'system design', 'HR'"],
  "question_types": ["types of questions: DSA, SQL, ML theory, system design, case study, behavioral"],
  "topics_covered": ["specific topics: e.g. 'window functions', 'Kafka internals', 'transformer architecture'"],
  "outcome": "offer/rejected/ongoing/unknown",
  "difficulty": "easy/medium/hard/unknown",
  "sentiment": "positive/negative/neutral",
  "key_insight": "one sentence summary of most useful insight from this post, or null",
  "india_specific": true/false
}}

Return only valid JSON, no explanation."""


# ── Mode: Skills extraction ───────────────────────────────────────────────────
def run_skills_extraction(df: pd.DataFrame, client, limit: int = None, save_path: Path = None) -> pd.DataFrame:
    """Extract skills from job descriptions using Groq."""
    needs_processing = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (df["llm_skills"].fillna("{}") == "{}")
    ].copy()

    if limit:
        needs_processing = needs_processing.head(limit)

    total   = len(needs_processing)
    success = 0
    failed  = 0
    print(f"[Skills] Processing {total} jobs...")
    print(f"[Skills] Pacing: {REQUEST_DELAY}s between requests (~{int(60/REQUEST_DELAY)} RPM)\n")

    for i, (idx, row) in enumerate(needs_processing.iterrows()):
        title = str(row.get("title", "") or "")
        desc  = str(row.get("description_clean", "") or "")[:3000]

        if i > 0:
            time.sleep(REQUEST_DELAY)

        print(f"  [{i+1}/{total}] {title[:50]}...", end=" ", flush=True)

        prompt = SKILLS_PROMPT.format(title=title, description=desc)
        result = call_gemini(client, prompt)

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
            success += 1

            # ── Save after every successful job so resume works ───────────────
            if save_path is not None:
                df.to_parquet(save_path, index=False)

        else:
            failed += 1

    print(f"\n[Skills] Done — ✓ {success} succeeded, ✗ {failed} failed out of {total}")
    return df


# ── Mode: Responsibilities ────────────────────────────────────────────────────
def run_responsibilities(df: pd.DataFrame, client, limit: int = None, save_path: Path = None) -> pd.DataFrame:
    needs = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (df["llm_responsibilities"].fillna("{}") == "{}")
    ].copy()

    if limit:
        needs = needs.head(limit)

    total   = len(needs)
    success = 0
    failed  = 0
    print(f"[Responsibilities] Processing {total} jobs...")
    print(f"[Responsibilities] Pacing: {REQUEST_DELAY}s between requests\n")

    for i, (idx, row) in enumerate(needs.iterrows()):
        title       = str(row.get("title", "") or "")
        role_family = str(row.get("role_family", "") or "")
        desc        = str(row.get("description_clean", "") or "")[:3000]

        if i > 0:
            time.sleep(REQUEST_DELAY)

        print(f"  [{i+1}/{total}] {title[:50]}...", end=" ", flush=True)

        prompt = RESPONSIBILITIES_PROMPT.format(
            title=title, role_family=role_family, description=desc
        )
        result = call_gemini(client, prompt)

        if result:
            df.at[idx, "llm_responsibilities"] = json.dumps(result)
            print(f"✓ ({result.get('complexity', '?')} complexity)")
            success += 1

            # ── Save after every successful job ──────────────────────────────
            if save_path is not None:
                df.to_parquet(save_path, index=False)
        else:
            failed += 1

    print(f"\n[Responsibilities] Done — ✓ {success} succeeded, ✗ {failed} failed out of {total}")
    return df


# ── Mode: Use cases ───────────────────────────────────────────────────────────
def run_usecases(df: pd.DataFrame, client, limit: int = None, save_path: Path = None) -> pd.DataFrame:
    needs = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (df["llm_usecases"].fillna("{}") == "{}")
    ].copy()

    if limit:
        needs = needs.head(limit)

    total   = len(needs)
    success = 0
    failed  = 0
    print(f"[UseCases] Processing {total} jobs...")
    print(f"[UseCases] Pacing: {REQUEST_DELAY}s between requests\n")

    for i, (idx, row) in enumerate(needs.iterrows()):
        title   = str(row.get("title", "") or "")
        company = str(row.get("company", "") or "")
        desc    = str(row.get("description_clean", "") or "")[:3000]

        if i > 0:
            time.sleep(REQUEST_DELAY)

        print(f"  [{i+1}/{total}] {company} — {title[:40]}...", end=" ", flush=True)

        prompt = USECASES_PROMPT.format(
            title=title, company=company, description=desc
        )
        result = call_gemini(client, prompt)

        if result:
            df.at[idx, "llm_usecases"] = json.dumps(result)
            print(f"✓ ({result.get('primary_use_case', '?')})")
            success += 1

            # ── Save after every successful job ──────────────────────────────
            if save_path is not None:
                df.to_parquet(save_path, index=False)
        else:
            failed += 1

    print(f"\n[UseCases] Done — ✓ {success} succeeded, ✗ {failed} failed out of {total}")
    return df


# ── Mode: Interview classification ───────────────────────────────────────────
def run_interview_classification(client, limit: int = None):
    """Classify Reddit/HN posts as interview experiences and extract intelligence."""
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

    total   = len(candidates)
    success = 0
    failed  = 0
    print(f"[Interview] {total} interview-relevant items to classify\n")

    results = []
    for i, item in enumerate(candidates):
        title  = item.get("title", "") or ""
        body   = item.get("body", "")[:2000]
        source = item.get("source", item.get("_src", ""))

        if i > 0:
            time.sleep(REQUEST_DELAY)

        print(f"  [{i+1}/{total}] {source} | {(title or body)[:50]}...", end=" ", flush=True)

        prompt = INTERVIEW_CLASSIFICATION_PROMPT.format(
            source=source, title=title, body=body
        )
        result = call_gemini(client, prompt)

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
            success += 1
        else:
            print("✗ not interview / failed")
            failed += 1

    with open(out_file, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\n[Interview] Done — ✓ {success} classified, ✗ {failed} skipped out of {total}")
    print(f"[Interview] Saved → {out_file.name}")

    export_interview_md(results)
    return results


def export_interview_md(results: list[dict]):
    """Export classified interview experiences as readable markdown."""
    out = REPO_ROOT / "interview" / "data" / "research-exports" / f"llm-classified-interviews-{date.today()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)

    by_company = {}
    for r in results:
        company = r["llm_extract"].get("company_mentioned") or "Unknown"
        by_company.setdefault(company, []).append(r)

    lines = [
        "# LLM-Classified Interview Experiences — India AI/Data",
        "",
        f"Classified {date.today()} using Groq API.",
        f"Total experiences: {len(results)}",
        f"Companies covered: {len(by_company)}",
        "",
        "---",
        "",
    ]

    for company, items in sorted(by_company.items(), key=lambda x: -len(x[1])):
        lines += [f"## {company} ({len(items)} experiences)", ""]
        for item in items:
            ex = item["llm_extract"]
            lines += [
                f"### {ex.get('role_mentioned', 'Role unknown')} — {ex.get('outcome', '?').upper()}",
                f"**Source:** {item['source']} | **Date:** {item['created_date']} | **URL:** {item['url']}",
                f"**Stages:** {', '.join(ex.get('interview_stages', []) or ['unknown'])}",
                f"**Questions:** {', '.join(ex.get('question_types', []) or ['unknown'])}",
                f"**Topics:** {', '.join(ex.get('topics_covered', []) or ['unknown'])}",
                f"**Difficulty:** {ex.get('difficulty', '?')} | **Sentiment:** {ex.get('sentiment', '?')}",
                "",
            ]
            if ex.get("key_insight"):
                lines += [f"> 💡 {ex['key_insight']}", ""]
            if item.get("body_snippet"):
                lines += [item["body_snippet"][:400], ""]
            lines += ["---", ""]

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"[Export] Interview MD → {out.name}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["skills", "responsibilities", "usecases", "interview", "all"],
                        default="all")
    parser.add_argument("--limit", type=int, default=None,
                        help="Limit number of items to process (for testing)")
    args = parser.parse_args()

    if not GROQ_AVAILABLE:
        print("Install groq first:")
        print("  pip install groq")
        return

    # Load data
    p = None
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        candidate = PROCESSED / fname
        if candidate.exists():
            p = candidate
            break

    if p is None:
        print("[ERROR] No processed parquet found.")
        return

    # ── Load fresh from disk every run — picks up mid-run saves ──────────────
    df = pd.read_parquet(p)
    df = df[~df["is_duplicate"] & (df["source"] != "sample")].copy()
    df = df.reset_index(drop=True)   # ← fixes index mismatch after filter

    # Add LLM columns if missing
    for col in ["llm_skills", "llm_responsibilities", "llm_usecases"]:
        if col not in df.columns:
            df[col] = "{}"

    # ── Show resume status upfront ────────────────────────────────────────────
    skills_done  = (df["llm_skills"].fillna("{}") != "{}").sum()
    resp_done    = (df["llm_responsibilities"].fillna("{}") != "{}").sum()
    usecase_done = (df["llm_usecases"].fillna("{}") != "{}").sum()
    total        = len(df)

    print(f"[LLM Extract] {total} real jobs loaded")
    print(f"[LLM Extract] Mode: {args.mode}")
    print(f"[LLM Extract] Groq free tier: ~{int(60/REQUEST_DELAY)} RPM, {REQUEST_DELAY}s pre-request delay")
    print(f"[LLM Extract] Resume status:")
    print(f"              Skills         : {skills_done}/{total} done, {total - skills_done} remaining")
    print(f"              Responsibilities: {resp_done}/{total} done, {total - resp_done} remaining")
    print(f"              Use cases      : {usecase_done}/{total} done, {total - usecase_done} remaining")
    if args.limit:
        print(f"[LLM Extract] Limit: {args.limit} items")
    print()

    client = get_model()

    if args.mode in ("skills", "all"):
        print("── Skills Extraction ──────────────────────────────────")
        df = run_skills_extraction(df, client, limit=args.limit, save_path=p)
        df.to_parquet(p, index=False)
        df.to_csv(p.with_suffix(".csv"), index=False)
        print(f"Saved → {p.name}\n")

    if args.mode in ("responsibilities", "all"):
        print("── Responsibilities ───────────────────────────────────")
        df = run_responsibilities(df, client, limit=args.limit, save_path=p)
        df.to_parquet(p, index=False)
        df.to_csv(p.with_suffix(".csv"), index=False)
        print(f"Saved → {p.name}\n")

    if args.mode in ("usecases", "all"):
        print("── Use Cases ──────────────────���───────────────────────")
        df = run_usecases(df, client, limit=args.limit, save_path=p)
        df.to_parquet(p, index=False)
        df.to_csv(p.with_suffix(".csv"), index=False)
        print(f"Saved → {p.name}\n")

    if args.mode in ("interview", "all"):
        print("── Interview Classification ────────────────────────────")
        run_interview_classification(client, limit=args.limit)

    print("── DONE ───────────────────────────────────────────────")
    print("  LLM extracts → data/processed/llm_extracts/")
    print(f"  Updated parquet → data/processed/{p.name}")
    print("  Interview MD → interview/data/research-exports/")


if __name__ == "__main__":
    main()