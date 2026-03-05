"""
collect_wellfound.py
Collects AI/ML/Data engineering job postings from Wellfound (AngelList Talent).

Usage:
    python collect_wellfound.py --query "machine learning engineer" --location "India" --max 200
    python collect_wellfound.py --query "data engineer" --location "Bengaluru" --max 100

Output:
    data/raw/wellfound/<YYYY-MM-DD>.jsonl
"""

import argparse
import json
import time
import re
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

# ── Path setup ──────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = REPO_ROOT / "data" / "raw" / "wellfound"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# ── Constants ────────────────────────────────────────────────────────────────
BASE_URL = "https://wellfound.com"
SEARCH_URL = "https://wellfound.com/jobs"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}
DELAY_SECONDS = 2.0   # be respectful


# ── Retry wrapper ─────────────────────────────────────────────────────────────
@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def get_page(url: str, params: dict = None) -> requests.Response:
    resp = requests.get(url, headers=HEADERS, params=params, timeout=15)
    resp.raise_for_status()
    return resp


# ── Parsers ───────────────────────────────────────────────────────────────────
def parse_job_card(card, date_scraped: str) -> dict:
    """
    Parse a single job card from Wellfound search results.
    NOTE: Wellfound's HTML structure changes periodically.
    Update selectors here if extraction breaks.
    """
    job = {
        "source": "wellfound",
        "source_url": "",
        "date_scraped": date_scraped,
        "date_posted": None,
        "company": "",
        "title": "",
        "location": "",
        "location_type": "unknown",
        "salary_raw": None,
        "skills_raw": [],
        "description_raw": "",
    }

    # Title + URL
    title_tag = card.select_one("a[data-test='JobListingTitle']") or card.select_one("h2 a")
    if title_tag:
        job["title"] = title_tag.get_text(strip=True)
        href = title_tag.get("href", "")
        job["source_url"] = BASE_URL + href if href.startswith("/") else href

    # Company
    company_tag = card.select_one("[data-test='StartupResult'] a") or card.select_one(".company-name")
    if company_tag:
        job["company"] = company_tag.get_text(strip=True)

    # Location
    location_tags = card.select("[data-test='JobListing__Location'], .location")
    if location_tags:
        job["location"] = " | ".join(t.get_text(strip=True) for t in location_tags)
        loc_text = job["location"].lower()
        if "remote" in loc_text:
            job["location_type"] = "remote"
        elif "hybrid" in loc_text:
            job["location_type"] = "hybrid"
        else:
            job["location_type"] = "onsite"

    # Salary
    salary_tag = card.select_one("[data-test='JobListing__Compensation']")
    if salary_tag:
        job["salary_raw"] = salary_tag.get_text(strip=True)

    # Skills/tags
    skill_tags = card.select(".tag, [data-test='JobListing__Tags'] span")
    job["skills_raw"] = [t.get_text(strip=True) for t in skill_tags if t.get_text(strip=True)]

    return job


def fetch_job_description(url: str) -> str:
    """Fetch full job description from individual job page."""
    if not url:
        return ""
    try:
        time.sleep(DELAY_SECONDS)
        resp = get_page(url)
        soup = BeautifulSoup(resp.text, "lxml")
        # Wellfound job description container
        desc_div = (
            soup.select_one("[data-test='JobListing__Description']")
            or soup.select_one(".job-description")
            or soup.select_one("article")
        )
        if desc_div:
            return desc_div.get_text(separator="\n", strip=True)
    except Exception as e:
        print(f"  [WARN] Could not fetch description from {url}: {e}")
    return ""


# ── Main collector ────────────────────────────────────────────────────────────
def collect(query: str, location: str = "India", max_jobs: int = 200) -> list[dict]:
    """
    Collect jobs matching `query` in `location` from Wellfound.
    Returns list of raw job dicts.

    NOTE: Wellfound is largely JS-rendered. This requests-based approach
    works for the static fallback. For full JS rendering, switch to:
        from playwright.sync_api import sync_playwright
    See collect_wellfound_playwright.py for the Playwright version.
    """
    jobs = []
    date_scraped = str(date.today())
    page = 1

    print(f"[Wellfound] Collecting '{query}' in '{location}' (max {max_jobs})")

    while len(jobs) < max_jobs:
        params = {
            "q": query,
            "location": location,
            "page": page,
        }
        try:
            time.sleep(DELAY_SECONDS)
            resp = get_page(SEARCH_URL, params=params)
            soup = BeautifulSoup(resp.text, "lxml")
        except Exception as e:
            print(f"  [ERROR] Page {page} failed: {e}")
            break

        cards = soup.select("[data-test='JobListings'] li, .job-listing")
        if not cards:
            print(f"  [INFO] No cards found on page {page}. Stopping.")
            break

        for card in cards:
            if len(jobs) >= max_jobs:
                break
            job = parse_job_card(card, date_scraped)
            if not job["title"]:
                continue
            # Fetch full description (optional — slower but richer)
            # Uncomment the next line to enable full description fetch:
            # job["description_raw"] = fetch_job_description(job["source_url"])
            jobs.append(job)
            print(f"  [{len(jobs):03d}] {job['company']} — {job['title']}")

        page += 1

    print(f"[Wellfound] Collected {len(jobs)} jobs.")
    return jobs


# ── Writer ────────────────────────────────────────────────────────────────────
def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out_path = RAW_DIR / f"wellfound_{slug}_{today}.jsonl"
    with open(out_path, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Wellfound] Wrote {len(jobs)} records → {out_path}")
    return out_path


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Collect jobs from Wellfound")
    parser.add_argument("--query", default="machine learning engineer", help="Search query")
    parser.add_argument("--location", default="India", help="Location filter")
    parser.add_argument("--max", type=int, default=200, help="Max jobs to collect")
    args = parser.parse_args()

    jobs = collect(query=args.query, location=args.location, max_jobs=args.max)
    if jobs:
        write_jsonl(jobs, args.query)
    else:
        print("[WARN] No jobs collected.")


if __name__ == "__main__":
    main()
