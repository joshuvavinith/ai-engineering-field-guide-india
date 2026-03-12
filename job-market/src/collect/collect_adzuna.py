"""
collect_adzuna.py
Fetches India AI/Data jobs from Adzuna API.
No browser needed — clean structured JSON responses.

Free tier: 10,000 calls/month
API docs:  https://developer.adzuna.com/overview

Run:
    python job-market/src/collect/collect_adzuna.py --limit 100   # test
    python job-market/src/collect/collect_adzuna.py               # full scrape

Output:
    data/raw/adzuna/adzuna_jobs_YYYY-MM-DD.jsonl
"""

import argparse
import json
import os
import re
import time
from collections import Counter
from datetime import date
from pathlib import Path

import requests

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

# ── Paths ─────────────────────────────────────────────────────────────────────
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
OUT_DIR    = REPO_ROOT / "data" / "raw" / "adzuna"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Adzuna API config ─────────────────────────────────────────────────────────
# v1 endpoint — stable, works for India (country code: in)
BASE_URL        = "https://api.adzuna.com/v1/api/jobs/in/search"
RESULTS_PER_PAG = 50      # max per page
REQUEST_DELAY   = 1.5     # polite delay between requests
MAX_PAGES       = 10      # 10 × 50 = 500 max per keyword

# ── Search keywords ───────────────────────────────────────────────────────────
SEARCHES = [
    "data engineer",
    "data scientist",
    "machine learning engineer",
    "AI engineer",
    "MLOps engineer",
    "data analyst",
    "analytics engineer",
    "LLM engineer",
    "generative AI engineer",
    "deep learning engineer",
    "NLP engineer",
    "business intelligence engineer",
    "senior data engineer",
    "senior data scientist",
    "lead data engineer",
    "principal data scientist",
]

# ── India locations ───────────────────────────────────────────────────────────
# "india" = nationwide, then top cities for more coverage
LOCATIONS = [
    "india",
    "Bangalore",
    "Mumbai",
    "Hyderabad",
    "Delhi",
    "Pune",
    "Chennai",
]


# ── API call ──────────────────────────────────────────────────────────────────
def fetch_page(app_id: str, app_key: str, what: str, where: str, page: int) -> dict:
    """Fetch one page from Adzuna v1 API."""
    url = f"{BASE_URL}/{page}"

    params = {
        "app_id":           app_id,
        "app_key":          app_key,
        "results_per_page": RESULTS_PER_PAG,
        "what":             what,
        "where":            where,      # never empty — caller must pass valid string
        "sort_by":          "date",     # newest first
    }

    resp = requests.get(
        url,
        params=params,
        headers={"Accept": "application/json"},   # content-type as header, NOT query param
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


# ── Parse one job ─────────────────────────────────────────────────────────────
def parse_job(raw: dict, keyword: str, location: str) -> dict:
    """Normalise raw Adzuna job dict into project schema."""

    # Salary
    salary_min = raw.get("salary_min")
    salary_max = raw.get("salary_max")
    if salary_min and salary_max:
        salary_raw = f"₹{int(salary_min):,} - ₹{int(salary_max):,}"
    elif salary_min:
        salary_raw = f"₹{int(salary_min):,}+"
    else:
        salary_raw = ""

    # Nested fields
    loc_obj     = raw.get("location", {})
    cat_obj     = raw.get("category", {})
    company_obj = raw.get("company",  {})

    location_str = loc_obj.get("display_name", "") if isinstance(loc_obj, dict) else ""
    category     = cat_obj.get("label", "")         if isinstance(cat_obj, dict) else ""
    company_name = company_obj.get("display_name", "") if isinstance(company_obj, dict) else ""

    desc      = raw.get("description", "") or ""
    desc_clean = re.sub(r"\s+", " ", desc).strip()

    return {
        "job_id":            f"adzuna_{raw.get('id', '')}",
        "title":             raw.get("title", ""),
        "company":           company_name,
        "location":          location_str,
        "description":       desc,
        "description_clean": desc_clean,
        "salary_raw":        salary_raw,
        "salary_min":        salary_min,
        "salary_max":        salary_max,
        "posted_date":       (raw.get("created", "") or "")[:10],
        "source_url":        raw.get("redirect_url", ""),
        "category":          category,
        "contract_type":     raw.get("contract_type", "") or "",
        "contract_time":     raw.get("contract_time", "") or "",
        "search_keyword":    keyword,
        "search_location":   location,
        "source":            "adzuna",
        "scraped_date":      str(date.today()),
    }


# ── Main scrape loop ──────────────────────────────────────────────────────────
def scrape_all(app_id: str, app_key: str, limit: int = None) -> list[dict]:
    all_jobs  = []
    seen_ids  = set()
    api_calls = 0

    for keyword in SEARCHES:
        for where in LOCATIONS:
            print(f"\n[Adzuna] '{keyword}' | {where}")

            for page in range(1, MAX_PAGES + 1):
                # Hard limit check
                if limit and len(all_jobs) >= limit:
                    print(f"[Adzuna] Limit {limit} reached — stopping")
                    return all_jobs

                print(f"  Page {page}...", end=" ", flush=True)

                try:
                    data      = fetch_page(app_id, app_key, keyword, where, page)
                    api_calls += 1

                    raw_jobs  = data.get("results", [])
                    total_avail = data.get("count", 0)

                    if not raw_jobs:
                        print("no results — next keyword")
                        break

                    new = 0
                    for raw in raw_jobs:
                        job_id = raw.get("id", "")
                        if job_id and job_id not in seen_ids:
                            seen_ids.add(job_id)
                            all_jobs.append(parse_job(raw, keyword, where))
                            new += 1

                    print(f"{new} new | running total: {len(all_jobs)} "
                          f"(API reports {total_avail} available)")

                    # Stop paging if we've exhausted available results
                    fetched_so_far = page * RESULTS_PER_PAG
                    if fetched_so_far >= total_avail:
                        break

                    time.sleep(REQUEST_DELAY)

                except requests.HTTPError as e:
                    status = e.response.status_code if e.response is not None else "?"
                    if status == 400:
                        # Print raw response for debugging
                        try:
                            print(f"\n  [400] Response: {e.response.text[:200]}")
                        except Exception:
                            pass
                        print(f"  [400] Bad request — skipping this combo")
                        break
                    elif status == 401:
                        print(f"\n[ERROR] Invalid credentials — check ADZUNA_APP_ID / ADZUNA_APP_KEY")
                        return all_jobs
                    elif status == 429:
                        print(f"\n  [429] Rate limited — waiting 60s...")
                        time.sleep(60)
                        continue
                    else:
                        print(f"\n  [HTTP {status}] {e} — skipping")
                        break

                except Exception as e:
                    print(f"\n  [ERROR] {e} — skipping")
                    break

            time.sleep(REQUEST_DELAY)

    print(f"\n[Adzuna] Total API calls used this run: {api_calls}")
    print(f"[Adzuna] Approx monthly usage: {api_calls}/10,000")
    return all_jobs


# ── Save ──────────────────────────────────────────────────────────────────────
def save(jobs: list[dict]) -> Path:
    out = OUT_DIR / f"adzuna_jobs_{date.today()}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Adzuna] Saved {len(jobs)} jobs → {out}")
    return out


# ── Summary ───────────────────────────────────────────────────────────────────
def print_summary(jobs: list[dict]):
    if not jobs:
        return

    locations   = Counter(j["location"].split(",")[0].strip() for j in jobs if j["location"])
    keywords    = Counter(j["search_keyword"] for j in jobs)
    with_salary = sum(1 for j in jobs if j["salary_raw"])
    with_desc   = sum(1 for j in jobs if len(j["description"]) > 100)

    print("\n── Scrape Summary ──────────────────────────────────────")
    print(f"  Total jobs       : {len(jobs)}")
    print(f"  With salary      : {with_salary} ({with_salary*100//len(jobs)}%)")
    print(f"  With description : {with_desc}  ({with_desc*100//len(jobs)}%)")
    print(f"\n  Top locations:")
    for loc, n in locations.most_common(7):
        print(f"    {loc:<25} {n}")
    print(f"\n  By keyword:")
    for kw, n in keywords.most_common(8):
        print(f"    {kw:<35} {n}")
    print("────────────────────────────────────────────────────────")


# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Scrape India AI/Data jobs from Adzuna API")
    parser.add_argument("--limit", type=int, default=None,
                        help="Stop after N jobs (omit for full scrape)")
    args = parser.parse_args()

    app_id  = os.environ.get("ADZUNA_APP_ID", "").strip()
    app_key = os.environ.get("ADZUNA_APP_KEY", "").strip()

    if not app_id or not app_key:
        print("[ERROR] Adzuna credentials not found in .env")
        print("  ADZUNA_APP_ID=your_app_id")
        print("  ADZUNA_APP_KEY=your_app_key")
        print("  Get free keys: https://developer.adzuna.com/dashboard")
        return

    print(f"[Adzuna] App ID  : {app_id[:8]}... ({len(app_id)} chars)")
    print(f"[Adzuna] App Key : {app_key[:8]}... ({len(app_key)} chars)")
    print(f"[Adzuna] Keywords: {len(SEARCHES)}")
    print(f"[Adzuna] Locations: {len(LOCATIONS)} ({', '.join(LOCATIONS)})")
    print(f"[Adzuna] Max per keyword/location: {MAX_PAGES * RESULTS_PER_PAG}")
    if args.limit:
        print(f"[Adzuna] Hard limit: {args.limit} jobs")
    print()

    jobs = scrape_all(app_id, app_key, limit=args.limit)

    if jobs:
        save(jobs)
        print_summary(jobs)
        print(f"\nNext steps:")
        print(f"  python job-market/src/process/process_jobs.py")
        print(f"  python job-market/src/analyze/llm_extract.py --mode skills")
    else:
        print("[Adzuna] No jobs fetched — check credentials")


if __name__ == "__main__":
    main()