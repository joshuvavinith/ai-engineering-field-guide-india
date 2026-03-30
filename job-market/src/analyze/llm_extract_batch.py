"""
llm_extract_batch.py
OpenAI Batch API — extracts skills + responsibilities + usecases
from ALL jobs in ONE single prompt per job.

Cost:  ~$0.37 for 6,000 jobs (50% batch discount)
Time:  submit now → results in ~2-24 hours
Resume: re-run safely — skips already-extracted jobs

Usage:
    pip install openai
    Add OPENAI_API_KEY=sk-... to .env

    # Step 1 — Submit batch
    python job-market/src/analyze/llm_extract_batch.py --mode submit

    # Step 2 — Check status (run anytime)
    python job-market/src/analyze/llm_extract_batch.py --mode status

    # Step 3 — Download + parse results (once status = completed)
    python job-market/src/analyze/llm_extract_batch.py --mode download

    # OR — Auto-poll until done then download
    python job-market/src/analyze/llm_extract_batch.py --mode auto
"""

import argparse
import json
import os
import time
from datetime import date
from pathlib import Path

import pandas as pd

# ── Load .env ─────────────────────────────────────────────────────────────────
def load_env():
    here = Path(__file__).resolve().parent
    for folder in [here] + list(here.parents):
        env = folder / ".env"
        if env.exists():
            for line in env.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())
            return

load_env()

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False
    print("[WARN] openai not installed. Run: pip install openai")

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"
BATCH_DIR  = REPO_ROOT / "data" / "processed" / "batch"
BATCH_DIR.mkdir(parents=True, exist_ok=True)

# Batch state file — stores batch_id so you can check status later
BATCH_STATE = BATCH_DIR / "batch_state.json"

MODEL = "gpt-4o-mini"

# ── Combined prompt — extracts ALL 3 modes in one shot ────────────────────────
COMBINED_PROMPT = """You are an expert analyst of AI/Data engineering job descriptions for the India tech market.

Analyze this job description and extract ALL of the following in one response.

Job Title: {title}
Company: {company}
Job Description:
{description}

Return a single JSON object with exactly these 3 top-level keys:

{{
  "skills": {{
    "required_skills": ["must-have skills explicitly stated"],
    "preferred_skills": ["nice-to-have or bonus skills"],
    "programming_languages": ["Python", "SQL", "Java", "Scala", "R", "Go"],
    "frameworks_libraries": ["PyTorch", "TensorFlow", "Pandas", "Spark", "FastAPI"],
    "cloud_platforms": ["AWS", "GCP", "Azure"],
    "data_tools": ["Airflow", "Kafka", "dbt", "Databricks", "Snowflake", "Redshift"],
    "ml_concepts": ["RAG", "fine-tuning", "feature engineering", "A/B testing"],
    "soft_skills": ["communication", "problem-solving"],
    "experience_years": "e.g. '3-5 years' or null if not mentioned",
    "seniority_inferred": "one of: fresher/junior/mid/senior/staff"
  }},
  "responsibilities": {{
    "core_responsibilities": ["3-5 main day-to-day tasks"],
    "technical_responsibilities": ["specific technical work items"],
    "collaboration_responsibilities": ["cross-team work, stakeholder interaction"],
    "ownership_scope": "brief phrase of what this person owns e.g. 'ML pipelines in production'",
    "impact_level": "one of: individual/team/org/company",
    "complexity": "one of: low/medium/high",
    "summary": "one sentence describing what this role actually does"
  }},
  "usecases": {{
    "primary_use_case": "main problem solved e.g. 'fraud detection' or 'recommendation engine'",
    "use_case_category": "one of: fraud/risk, recommendations, forecasting, nlp/search, computer-vision, genai/llm, analytics/reporting, data-platform, mlops, other",
    "domain": "one of: fintech, ecommerce, food-delivery, healthcare, edtech, enterprise, saas, other",
    "ai_ml_intensity": "one of: low/medium/high",
    "india_specific": true or false,
    "use_case_tags": ["2-4 specific tags e.g. 'real-time', 'large-scale', 'indic-language'"]
  }}
}}

Rules:
- Return ONLY valid JSON, no explanation, no markdown
- If a field has no data, use [] for lists, null for strings, false for booleans
- Never return null for array fields — use [] instead
- Keep all list items as plain strings
- seniority_inferred must be exactly one of: fresher/junior/mid/senior/staff
- use_case_category must be exactly one of the listed options
- domain must be exactly one of the listed options"""


# ── Safe defaults for missing/malformed LLM output ───────────────────────────
SKILLS_DEFAULT = {
    "required_skills": [],
    "preferred_skills": [],
    "programming_languages": [],
    "frameworks_libraries": [],
    "cloud_platforms": [],
    "data_tools": [],
    "ml_concepts": [],
    "soft_skills": [],
    "experience_years": None,
    "seniority_inferred": "unknown",
}

RESPONSIBILITIES_DEFAULT = {
    "core_responsibilities": [],
    "technical_responsibilities": [],
    "collaboration_responsibilities": [],
    "ownership_scope": None,
    "impact_level": "unknown",
    "complexity": "unknown",
    "summary": None,
}

USECASES_DEFAULT = {
    "primary_use_case": None,
    "use_case_category": "other",
    "domain": "other",
    "ai_ml_intensity": "unknown",
    "india_specific": False,
    "use_case_tags": [],
}

VALID_SENIORITY      = {"fresher", "junior", "mid", "senior", "staff", "unknown"}
VALID_USE_CASE_CAT   = {"fraud/risk", "recommendations", "forecasting", "nlp/search",
                        "computer-vision", "genai/llm", "analytics/reporting",
                        "data-platform", "mlops", "other"}
VALID_DOMAINS        = {"fintech", "ecommerce", "food-delivery", "healthcare",
                        "edtech", "enterprise", "saas", "other"}
VALID_INTENSITY      = {"low", "medium", "high", "unknown"}
VALID_IMPACT         = {"individual", "team", "org", "company", "unknown"}
VALID_COMPLEXITY     = {"low", "medium", "high", "unknown"}


def safe_list(val, default=None) -> list:
    """Ensure value is a list of strings — never None."""
    if val is None:
        return default or []
    if isinstance(val, list):
        return [str(x).strip() for x in val if x is not None and str(x).strip()]
    if isinstance(val, str):
        return [val.strip()] if val.strip() else []
    return []


def safe_str(val, default=None) -> str | None:
    """Ensure value is a clean string or None."""
    if val is None or val == "" or val == "null":
        return default
    return str(val).strip() or default


def safe_enum(val, valid_set: set, default: str) -> str:
    """Ensure value is one of the valid options."""
    if val and str(val).strip().lower() in valid_set:
        return str(val).strip().lower()
    return default


def safe_bool(val, default=False) -> bool:
    """Ensure value is a bool."""
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.lower() in ("true", "1", "yes")
    return default


def validate_and_fix(result: dict) -> dict:
    """
    Validate and fix LLM output.
    Handles: missing keys, wrong types, null arrays, invalid enum values.
    Returns a clean dict with all 3 sections guaranteed to be present.
    """
    if not isinstance(result, dict):
        return {
            "skills": SKILLS_DEFAULT.copy(),
            "responsibilities": RESPONSIBILITIES_DEFAULT.copy(),
            "usecases": USECASES_DEFAULT.copy(),
        }

    # ── Skills ────────────────────────────────────────────────────────────────
    raw_skills = result.get("skills") or {}
    if not isinstance(raw_skills, dict):
        raw_skills = {}

    skills = {
        "required_skills":      safe_list(raw_skills.get("required_skills")),
        "preferred_skills":     safe_list(raw_skills.get("preferred_skills")),
        "programming_languages":safe_list(raw_skills.get("programming_languages")),
        "frameworks_libraries": safe_list(raw_skills.get("frameworks_libraries")),
        "cloud_platforms":      safe_list(raw_skills.get("cloud_platforms")),
        "data_tools":           safe_list(raw_skills.get("data_tools")),
        "ml_concepts":          safe_list(raw_skills.get("ml_concepts")),
        "soft_skills":          safe_list(raw_skills.get("soft_skills")),
        "experience_years":     safe_str(raw_skills.get("experience_years")),
        "seniority_inferred":   safe_enum(
            raw_skills.get("seniority_inferred"), VALID_SENIORITY, "unknown"
        ),
    }

    # ── Responsibilities ──────────────────────────────────────────────────────
    raw_resp = result.get("responsibilities") or {}
    if not isinstance(raw_resp, dict):
        raw_resp = {}

    responsibilities = {
        "core_responsibilities":          safe_list(raw_resp.get("core_responsibilities")),
        "technical_responsibilities":     safe_list(raw_resp.get("technical_responsibilities")),
        "collaboration_responsibilities": safe_list(raw_resp.get("collaboration_responsibilities")),
        "ownership_scope":                safe_str(raw_resp.get("ownership_scope")),
        "impact_level":                   safe_enum(
            raw_resp.get("impact_level"), VALID_IMPACT, "unknown"
        ),
        "complexity":                     safe_enum(
            raw_resp.get("complexity"), VALID_COMPLEXITY, "unknown"
        ),
        "summary":                        safe_str(raw_resp.get("summary")),
    }

    # ── Use cases ─────────────────────────────────────────────────────────────
    raw_uc = result.get("usecases") or {}
    if not isinstance(raw_uc, dict):
        raw_uc = {}

    usecases = {
        "primary_use_case":  safe_str(raw_uc.get("primary_use_case")),
        "use_case_category": safe_enum(
            raw_uc.get("use_case_category"), VALID_USE_CASE_CAT, "other"
        ),
        "domain":            safe_enum(raw_uc.get("domain"), VALID_DOMAINS, "other"),
        "ai_ml_intensity":   safe_enum(
            raw_uc.get("ai_ml_intensity"), VALID_INTENSITY, "unknown"
        ),
        "india_specific":    safe_bool(raw_uc.get("india_specific")),
        "use_case_tags":     safe_list(raw_uc.get("use_case_tags")),
    }

    return {
        "skills":            skills,
        "responsibilities":  responsibilities,
        "usecases":          usecases,
    }


# ── Build all_skills flat list from skills dict ───────────────────────────────
def build_all_skills(skills: dict) -> list[str]:
    """Merge all skill lists into one deduplicated flat list."""
    combined = (
        skills.get("required_skills", []) +
        skills.get("preferred_skills", []) +
        skills.get("programming_languages", []) +
        skills.get("frameworks_libraries", []) +
        skills.get("cloud_platforms", []) +
        skills.get("data_tools", []) +
        skills.get("ml_concepts", [])
    )
    return list(dict.fromkeys(combined))   # deduplicate preserving order


# ── Load parquet ──────────────────────────────────────────────────────────────
def load_df() -> tuple[pd.DataFrame, Path]:
    """Load the processed parquet — same logic as llm_extract.py."""
    p = None
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        candidate = PROCESSED / fname
        if candidate.exists():
            p = candidate
            break

    if p is None:
        raise FileNotFoundError(
            "[ERROR] No processed parquet found in data/processed/\n"
            "Run: python job-market/src/process/process_jobs.py"
        )

    df = pd.read_parquet(p)

    # Filter out duplicates and sample data — same as llm_extract.py
    mask = ~df["is_duplicate"]
    if "source" in df.columns:
        mask &= (df["source"] != "sample")
    df = df[mask].copy()
    df = df.reset_index(drop=True)

    # Add LLM columns if missing
    for col in ["llm_skills", "llm_responsibilities", "llm_usecases", "skills_extracted"]:
        if col not in df.columns:
            df[col] = "{}" if col != "skills_extracted" else "[]"

    return df, p


# ── Step 1: Build batch JSONL + submit ───────────────────────────────────────
def submit_batch(client, limit: int = None) -> str:
    """Build batch JSONL file and submit to OpenAI Batch API."""
    df, _ = load_df()

    # Only process jobs not yet done — check all 3 columns
    needs = df[
        (df["description_clean"].fillna("").str.len() > 100) &
        (
            (df["llm_skills"].fillna("{}") == "{}") |
            (df["llm_responsibilities"].fillna("{}") == "{}") |
            (df["llm_usecases"].fillna("{}") == "{}")
        )
    ].copy()

    if limit:
        needs = needs.head(limit)

    total = len(needs)
    already_done = len(df) - total
    print(f"[Batch] Total jobs      : {len(df)}")
    print(f"[Batch] Already done    : {already_done}")
    print(f"[Batch] To process      : {total}")
    if limit:
        print(f"[Batch] Limited to      : {limit}")

    if total == 0:
        print("[Batch] Nothing to process — all jobs already extracted!")
        return ""

    # Estimate cost
    avg_tokens_in  = 900    # ~1,500 chars desc + prompt overhead
    avg_tokens_out = 400    # combined JSON output
    total_in_m  = (total * avg_tokens_in)  / 1_000_000
    total_out_m = (total * avg_tokens_out) / 1_000_000
    cost_est = (total_in_m * 0.075) + (total_out_m * 0.30)   # batch = 50% off
    print(f"\n[Batch] Estimated cost  : ${cost_est:.2f} (batch 50% discount)")
    print(f"[Batch] Estimated tokens: {total*(avg_tokens_in+avg_tokens_out)/1000:.0f}K")

    # Build JSONL
    batch_input = BATCH_DIR / f"batch_input_{date.today()}.jsonl"
    count = 0
    with open(batch_input, "w", encoding="utf-8") as f:
        for idx, row in needs.iterrows():
            job_id = str(row.get("job_id", idx))
            title  = str(row.get("title", "") or "")
            company= str(row.get("company", "") or "")
            desc   = str(row.get("description_clean", "") or "")[:2000]   # 2000 chars = ~500 tokens

            # Skip if description too short
            if len(desc.strip()) < 50:
                continue

            prompt = COMBINED_PROMPT.format(
                title=title, company=company, description=desc
            )

            request = {
                "custom_id": f"{job_id}",
                "method": "POST",
                "url": "/v1/chat/completions",
                "body": {
                    "model": MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                    "max_tokens": 800,
                }
            }
            f.write(json.dumps(request, ensure_ascii=False) + "\n")
            count += 1

    print(f"\n[Batch] Wrote {count} requests → {batch_input.name}")

    # Upload file
    print("[Batch] Uploading to OpenAI...", end=" ", flush=True)
    with open(batch_input, "rb") as f:
        uploaded = client.files.create(file=f, purpose="batch")
    print(f"✓ File ID: {uploaded.id}")

    # Submit batch
    print("[Batch] Submitting batch...", end=" ", flush=True)
    batch = client.batches.create(
        input_file_id=uploaded.id,
        endpoint="/v1/chat/completions",
        completion_window="24h",
        metadata={"description": f"India AI/Data JD extraction — {date.today()} — {count} jobs"},
    )
    print(f"✓ Batch ID: {batch.id}")

    # Save state
    state = {
        "batch_id":       batch.id,
        "input_file_id":  uploaded.id,
        "submitted_date": str(date.today()),
        "job_count":      count,
        "status":         batch.status,
        "input_file":     str(batch_input),
    }
    BATCH_STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    print(f"\n[Batch] ✅ Submitted!")
    print(f"[Batch] Batch ID  : {batch.id}")
    print(f"[Batch] Status    : {batch.status}")
    print(f"[Batch] Jobs      : {count}")
    print(f"\nCheck status:")
    print(f"  python job-market/src/analyze/llm_extract_batch.py --mode status")
    print(f"\nDownload when completed:")
    print(f"  python job-market/src/analyze/llm_extract_batch.py --mode download")

    return batch.id


# ── Step 2: Check status ──────────────────────────────────────────────────────
def check_status(client) -> dict:
    """Check batch status."""
    if not BATCH_STATE.exists():
        print("[ERROR] No batch state found. Run --mode submit first.")
        return {}

    state = json.loads(BATCH_STATE.read_text())
    batch_id = state["batch_id"]

    batch = client.batches.retrieve(batch_id)

    # Update state
    state["status"] = batch.status
    BATCH_STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    counts = batch.request_counts
    done   = counts.completed if counts else 0
    failed = counts.failed    if counts else 0
    total  = counts.total     if counts else state.get("job_count", "?")

    print(f"\n[Batch] Status    : {batch.status.upper()}")
    print(f"[Batch] Batch ID  : {batch_id}")
    print(f"[Batch] Submitted : {state['submitted_date']}")
    print(f"[Batch] Progress  : {done}/{total} completed, {failed} failed")

    if batch.status == "completed":
        print(f"\n✅ Done! Download results:")
        print(f"  python job-market/src/analyze/llm_extract_batch.py --mode download")
        state["output_file_id"] = batch.output_file_id
        BATCH_STATE.write_text(json.dumps(state, indent=2), encoding="utf-8")

    elif batch.status == "failed":
        print(f"\n❌ Batch failed. Check OpenAI dashboard.")
        if batch.errors:
            for err in batch.errors.data or []:
                print(f"   Error: {err}")

    elif batch.status in ("validating", "in_progress", "finalizing"):
        pct = f"{done/total*100:.0f}%" if isinstance(total, int) and total > 0 else "?"
        print(f"[Batch] Progress  : {pct} — check again in 30 minutes")

    return state


# ── Step 3: Download + parse results ─────────────────────────────────────────
def download_and_parse(client) -> int:
    """Download batch results and write back to parquet."""
    if not BATCH_STATE.exists():
        print("[ERROR] No batch state found. Run --mode submit first.")
        return 0

    state    = json.loads(BATCH_STATE.read_text())
    batch_id = state["batch_id"]

    # Get fresh batch info
    batch = client.batches.retrieve(batch_id)

    if batch.status != "completed":
        print(f"[ERROR] Batch status is '{batch.status}' — not completed yet.")
        print(f"        Check again with: --mode status")
        return 0

    output_file_id = batch.output_file_id
    if not output_file_id:
        print("[ERROR] No output file ID found.")
        return 0

    # Download results
    print(f"[Batch] Downloading results (file: {output_file_id})...", end=" ", flush=True)
    content = client.files.content(output_file_id)
    raw_bytes = content.read()
    print(f"✓ ({len(raw_bytes)/1024:.0f} KB)")

    # Save raw output
    raw_out = BATCH_DIR / f"batch_output_{date.today()}.jsonl"
    raw_out.write_bytes(raw_bytes)
    print(f"[Batch] Raw output → {raw_out.name}")

    # Parse results
    results = {}
    errors  = 0
    skipped = 0

    for line in raw_bytes.decode("utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            errors += 1
            continue

        custom_id = item.get("custom_id", "")
        error     = item.get("error")
        response  = item.get("response", {})

        # Handle API-level errors
        if error:
            errors += 1
            continue

        # Extract content
        try:
            body    = response.get("body", {})
            choices = body.get("choices", [])
            if not choices:
                skipped += 1
                continue

            content_str = choices[0]["message"]["content"].strip()
            raw_result  = json.loads(content_str)

        except (KeyError, IndexError, json.JSONDecodeError) as e:
            errors += 1
            continue

        # Validate and fix
        clean = validate_and_fix(raw_result)
        results[custom_id] = clean

    print(f"[Batch] Parsed: {len(results)} ok, {errors} errors, {skipped} skipped")

    if not results:
        print("[ERROR] No results parsed — check raw output file")
        return 0

    # ── Write back to parquet ─────────────────────────────────────────────────
    df, p = load_df()

    updated = 0
    not_found = 0

    for job_id, extracted in results.items():
        # Match by job_id column
        mask = df["job_id"].astype(str) == str(job_id)
        matches = df[mask]

        if matches.empty:
            not_found += 1
            continue

        idx = matches.index[0]

        skills          = extracted["skills"]
        responsibilities= extracted["responsibilities"]
        usecases        = extracted["usecases"]

        all_skills = build_all_skills(skills)

        df.at[idx, "skills_extracted"]     = json.dumps(all_skills)
        df.at[idx, "llm_skills"]           = json.dumps(skills)
        df.at[idx, "llm_responsibilities"] = json.dumps(responsibilities)
        df.at[idx, "llm_usecases"]         = json.dumps(usecases)

        # Also update seniority if inferred and currently unknown
        seniority_inferred = skills.get("seniority_inferred", "unknown")
        if seniority_inferred != "unknown":
            current_seniority = str(df.at[idx, "seniority"] if "seniority" in df.columns else "unknown")
            if current_seniority in ("unknown", "", None):
                df.at[idx, "seniority"] = seniority_inferred

        updated += 1

    # Save
    df.to_parquet(p, index=False)
    df.to_csv(p.with_suffix(".csv"), index=False)

    print(f"\n[Batch] ✅ Written to parquet:")
    print(f"  Updated   : {updated} jobs")
    print(f"  Not found : {not_found} jobs (ID mismatch — check job_id column)")
    print(f"  Saved     → {p.name}")

    # Summary stats
    skills_done  = (df["llm_skills"].fillna("{}") != "{}").sum()
    resp_done    = (df["llm_responsibilities"].fillna("{}") != "{}").sum()
    uc_done      = (df["llm_usecases"].fillna("{}") != "{}").sum()
    total        = len(df)
    print(f"\n[Batch] Extraction coverage:")
    print(f"  Skills          : {skills_done}/{total} ({skills_done*100//total}%)")
    print(f"  Responsibilities: {resp_done}/{total} ({resp_done*100//total}%)")
    print(f"  Use cases       : {uc_done}/{total} ({uc_done*100//total}%)")

    return updated


# ── Auto mode — submit, poll, download ───────────────────────────────────────
def auto_mode(client, limit: int = None):
    """Submit, poll every 5 min, download when done."""
    batch_id = submit_batch(client, limit=limit)
    if not batch_id:
        return

    print(f"\n[Auto] Polling every 5 minutes until completed...")
    print(f"[Auto] Safe to Ctrl+C — re-run --mode download when ready\n")

    while True:
        time.sleep(300)   # 5 minutes
        state = check_status(client)
        if state.get("status") == "completed":
            print("\n[Auto] Completed! Downloading now...")
            download_and_parse(client)
            break
        elif state.get("status") in ("failed", "expired", "cancelled"):
            print(f"\n[Auto] Batch {state['status']} — cannot download.")
            break


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="OpenAI Batch API LLM extraction")
    parser.add_argument(
        "--mode",
        choices=["submit", "status", "download", "auto"],
        required=True,
        help=(
            "submit   — build JSONL + submit batch\n"
            "status   — check batch progress\n"
            "download — download + parse results into parquet\n"
            "auto     — submit + poll + download automatically"
        )
    )
    parser.add_argument("--limit", type=int, default=None,
                        help="Limit jobs to process (for testing, e.g. --limit 10)")
    args = parser.parse_args()

    if not OPENAI_AVAILABLE:
        print("Install openai SDK:")
        print("  pip install openai")
        return

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        print("[ERROR] OPENAI_API_KEY not found in .env")
        print("  Add: OPENAI_API_KEY=sk-...")
        print("  Get key: https://platform.openai.com/api-keys")
        return

    client = OpenAI(api_key=api_key)
    print(f"[Batch] OpenAI client ready ✓")
    print(f"[Batch] Model: {MODEL} (batch API — 50% off)\n")

    if args.mode == "submit":
        submit_batch(client, limit=args.limit)

    elif args.mode == "status":
        check_status(client)

    elif args.mode == "download":
        download_and_parse(client)

    elif args.mode == "auto":
        auto_mode(client, limit=args.limit)


if __name__ == "__main__":
    main()