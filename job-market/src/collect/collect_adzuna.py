"""
collect_adzuna.py - Fixed URL format (page number in path, not params)
Usage:
    python job-market/src/collect/collect_adzuna.py --query "data engineer" --max 100
"""

import argparse, json, os, re, time
from datetime import date
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "adzuna"
RAW_DIR.mkdir(parents=True, exist_ok=True)


def collect(query: str, max_jobs: int = 100) -> list[dict]:
    app_id  = os.getenv("ADZUNA_APP_ID")
    app_key = os.getenv("ADZUNA_APP_KEY")

    if not app_id or not app_key:
        print("[Adzuna] ERROR: Missing credentials in .env file.")
        print("  ADZUNA_APP_ID=your_id")
        print("  ADZUNA_APP_KEY=your_key")
        return []

    all_jobs = []
    date_scraped = str(date.today())
    page = 1

    print(f"[Adzuna] Collecting '{query}' in India (max {max_jobs})")

    while len(all_jobs) < max_jobs:
        # Page number goes IN the URL path: /search/1, /search/2 etc.
        url = f"https://api.adzuna.com/v1/api/jobs/in/search/{page}"
        params = {
            "app_id":           app_id,
            "app_key":          app_key,
            "what":             query,
            "results_per_page": min(50, max_jobs - len(all_jobs)),
        }

        try:
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"  [ERROR] Page {page}: {e}")
            break

        results = data.get("results", [])
        if not results:
            print(f"  [INFO] No more results on page {page}.")
            break

        for r in results:
            if len(all_jobs) >= max_jobs:
                break

            title   = r.get("title", "").strip()
            company = r.get("company", {}).get("display_name", "")
            location = r.get("location", {}).get("display_name", "")
            url_job  = r.get("redirect_url", "")
            description = r.get("description", "")
            date_posted = (r.get("created") or "")[:10] or None

            sal_min = r.get("salary_min")
            sal_max = r.get("salary_max")
            salary_raw    = None
            salary_min_lpa = None
            salary_max_lpa = None
            if sal_min and sal_max:
                salary_raw     = f"INR {int(sal_min):,} - {int(sal_max):,}"
                salary_min_lpa = round(sal_min / 100000, 1)
                salary_max_lpa = round(sal_max / 100000, 1)

            all_jobs.append({
                "source":         "adzuna",
                "source_url":     url_job,
                "date_scraped":   date_scraped,
                "date_posted":    date_posted,
                "company":        company,
                "title":          title,
                "location":       location,
                "experience_raw": "",
                "salary_raw":     salary_raw,
                "salary_min_lpa": salary_min_lpa,
                "salary_max_lpa": salary_max_lpa,
                "skills_raw":     [],
                "description_raw": description,
                "employment_type": "full-time",
            })
            sal_str = salary_raw or "no salary"
            print(f"  [{len(all_jobs):03d}] {company} -- {title} | {sal_str}")

        page += 1
        time.sleep(0.3)

    print(f"[Adzuna] Collected {len(all_jobs)} jobs.")
    with_salary = sum(1 for j in all_jobs if j.get("salary_raw"))
    print(f"[Adzuna] With salary data: {with_salary}/{len(all_jobs)}")
    return all_jobs


def write_jsonl(jobs, query):
    today = str(date.today())
    slug  = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out   = RAW_DIR / f"adzuna_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Adzuna] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--max",   type=int, default=100)
    args = parser.parse_args()
    jobs = collect(args.query, args.max)
    if jobs:
        write_jsonl(jobs, args.query)


if __name__ == "__main__":
    main()
