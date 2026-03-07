"""
collect_rise.py
Collects job postings from Rise Jobs public API — no auth needed, works immediately.

API: https://api.joinrise.io/api/v1/jobs/public

Usage:
    python job-market/src/collect/collect_rise.py --query "data engineer" --max 50
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path

import requests

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "rise"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://api.joinrise.io/api/v1/jobs/public"

ROLE_KEYWORDS = [
    "data engineer", "machine learning", "data scientist", "ai engineer",
    "llm", "mlops", "data analyst", "analytics", "genai", "nlp",
    "deep learning", "etl", "bi engineer", "software engineer", "backend",
    "python", "sql", "spark", "kafka",
]

INDIA_KEYWORDS = ["india", "bengaluru", "bangalore", "hyderabad", "pune",
                  "delhi", "mumbai", "chennai", "remote"]

def is_relevant(title: str) -> bool:
    return any(kw in title.lower() for kw in ROLE_KEYWORDS)

def is_india(location: str) -> bool:
    if not location:
        return False
    loc = location.lower()
    return any(kw in loc for kw in INDIA_KEYWORDS)


def collect(query: str, max_jobs: int = 100) -> list[dict]:
    all_jobs = []
    date_scraped = str(date.today())
    page = 1
    per_page = 20

    print(f"[Rise] Collecting '{query}' (max {max_jobs})")
    print(f"[Rise] Note: Rise is a global API — filtering for India + remote roles")

    headers = {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0",
    }

    while len(all_jobs) < max_jobs:
        params = {
            "search": query,
            "page":   page,
            "limit":  per_page,
        }

        try:
            resp = requests.get(BASE_URL, params=params, headers=headers, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except requests.exceptions.HTTPError as e:
            print(f"  [ERROR] HTTP {resp.status_code}: {e}")
            # Try alternative endpoint structure
            try:
                alt_url = f"https://api.joinrise.io/api/v1/jobs?search={query}&page={page}"
                resp = requests.get(alt_url, headers=headers, timeout=15)
                resp.raise_for_status()
                data = resp.json()
            except Exception as e2:
                print(f"  [ERROR] Alt endpoint also failed: {e2}")
                break
        except Exception as e:
            print(f"  [ERROR] Page {page}: {e}")
            break

        # Handle different response shapes
        results = (
            data.get("jobs") or
            data.get("results") or
            data.get("data") or
            (data if isinstance(data, list) else [])
        )

        if not results:
            print(f"  [INFO] No results on page {page}. Response keys: {list(data.keys()) if isinstance(data, dict) else 'list'}")
            break

        collected_this_page = 0
        for r in results:
            if len(all_jobs) >= max_jobs:
                break

            # Normalize fields — Rise API may use different key names
            title = (
                r.get("title") or r.get("job_title") or r.get("position") or ""
            ).strip()

            if not title or not is_relevant(title):
                continue

            location = (
                r.get("location") or r.get("city") or
                r.get("location_name") or ""
            )

            # Filter: India or remote only
            remote = r.get("remote") or r.get("is_remote") or False
            if not remote and not is_india(str(location)):
                continue

            company = (
                r.get("company") or
                r.get("company_name") or
                (r.get("company_info") or {}).get("name") or ""
            )

            url = (
                r.get("url") or r.get("job_url") or
                r.get("application_url") or r.get("link") or ""
            )

            salary_raw = None
            salary_min_lpa = None
            salary_max_lpa = None
            sal_min = r.get("salary_min") or r.get("min_salary")
            sal_max = r.get("salary_max") or r.get("max_salary")
            currency = r.get("salary_currency", "").upper()

            if sal_min and sal_max:
                if currency == "INR":
                    salary_raw = f"₹{int(sal_min):,} - ₹{int(sal_max):,}"
                    salary_min_lpa = round(sal_min / 100000, 1)
                    salary_max_lpa = round(sal_max / 100000, 1)
                elif currency == "USD":
                    salary_raw = f"${int(sal_min):,} - ${int(sal_max):,} USD"

            description = r.get("description") or r.get("job_description") or ""
            tags = r.get("tags") or r.get("skills") or r.get("tech_stack") or []
            date_posted = (r.get("posted_at") or r.get("created_at") or r.get("date") or "")[:10]

            all_jobs.append({
                "source":         "rise",
                "source_url":     url,
                "date_scraped":   date_scraped,
                "date_posted":    date_posted or None,
                "company":        company,
                "title":          title,
                "location":       str(location),
                "experience_raw": r.get("experience") or "",
                "salary_raw":     salary_raw,
                "salary_min_lpa": salary_min_lpa,
                "salary_max_lpa": salary_max_lpa,
                "skills_raw":     tags if isinstance(tags, list) else [],
                "description_raw": description,
                "employment_type": r.get("employment_type") or "full-time",
                "remote":         bool(remote),
            })
            collected_this_page += 1
            salary_str = salary_raw or "no salary"
            print(f"  [{len(all_jobs):03d}] {company} -- {title} | {salary_str}")

        if collected_this_page == 0 and len(results) > 0:
            print(f"  [INFO] Page {page} had {len(results)} results but none matched India/remote filter.")

        # Check pagination
        total = data.get("total") or data.get("count") or 0
        if page * per_page >= total and total > 0:
            break

        page += 1
        time.sleep(0.3)

    print(f"[Rise] Collected {len(all_jobs)} India/remote jobs.")
    return all_jobs


def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"rise_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Rise] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--max", type=int, default=100)
    args = parser.parse_args()
    jobs = collect(args.query, args.max)
    if jobs:
        write_jsonl(jobs, args.query)
    else:
        print("[Rise] 0 jobs. API may have changed — check https://api.joinrise.io/api/v1/jobs/public directly.")


if __name__ == "__main__":
    main()
