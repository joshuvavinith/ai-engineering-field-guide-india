"""
collect_company_pages.py
Collects job postings directly from Indian company career pages.

Each company has a custom scraper config. Playwright is used for JS-heavy pages.

Usage:
    python collect_company_pages.py --company swiggy
    python collect_company_pages.py --company all
    python collect_company_pages.py --list   # show available companies

Output:
    data/raw/company_pages/<company>_<YYYY-MM-DD>.jsonl
"""

import argparse
import json
import re
import time
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

# ── Path setup ──────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = REPO_ROOT / "data" / "raw" / "company_pages"
RAW_DIR.mkdir(parents=True, exist_ok=True)

DELAY = 1.5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


# ── Company configs ───────────────────────────────────────────────────────────
# Each entry: url, list_selector (finds job cards), title_selector,
#             location_selector, link_selector, uses_playwright
COMPANY_CONFIGS = {
    "flipkart": {
        "url": "https://www.flipkartcareers.com/#!/joblist",
        "uses_playwright": True,   # JS-rendered
        "note": "Requires Playwright. Run with --playwright flag."
    },
    "swiggy": {
        "url": "https://careers.swiggy.com/api/jobs?department=Engineering&location=India",
        "uses_playwright": False,
        "format": "json",          # API returns JSON directly
        "json_jobs_key": "data",
        "json_title_key": "title",
        "json_location_key": "location",
        "json_url_key": "url",
        "json_description_key": "description",
    },
    "razorpay": {
        "url": "https://razorpay.com/jobs/",
        "uses_playwright": False,
        "list_selector": ".job-listing, .opening-item",
        "title_selector": "h3, .job-title",
        "location_selector": ".location, .job-location",
        "link_selector": "a",
    },
    "phonepe": {
        "url": "https://www.phonepe.com/en/careers.html",
        "uses_playwright": True,
        "note": "Requires Playwright."
    },
    "cred": {
        "url": "https://careers.cred.club/",
        "uses_playwright": False,
        "list_selector": ".job-item, .open-position",
        "title_selector": ".job-title, h3",
        "location_selector": ".location",
        "link_selector": "a",
    },
    "zepto": {
        "url": "https://www.zepto.team/careers",
        "uses_playwright": True,
        "note": "Requires Playwright."
    },
    "krutrim": {
        "url": "https://krutrim.com/careers",
        "uses_playwright": False,
        "list_selector": ".job-card, .position",
        "title_selector": "h3, .title",
        "location_selector": ".location",
        "link_selector": "a",
    },
    "sarvam": {
        "url": "https://www.sarvam.ai/careers",
        "uses_playwright": False,
        "list_selector": ".job-listing, .role-card",
        "title_selector": "h3, .role-title",
        "location_selector": ".location",
        "link_selector": "a",
    },
    "meesho": {
        "url": "https://meesho.io/jobs",
        "uses_playwright": True,
        "note": "Requires Playwright."
    },
}

# Role keywords for filtering relevant jobs
ROLE_KEYWORDS = [
    "machine learning", "ml engineer", "data scientist", "data engineer",
    "genai", "llm", "ai engineer", "mlops", "data analyst", "analytics engineer",
    "nlp", "computer vision", "applied scientist", "research engineer",
    "platform engineer", "backend engineer", "software engineer",
    "etl", "data platform", "bi engineer", "business intelligence",
]


# ── Helpers ───────────────────────────────────────────────────────────────────
@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=2, max=8))
def get_page(url: str) -> requests.Response:
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp


def is_relevant(title: str) -> bool:
    title_lower = title.lower()
    return any(kw in title_lower for kw in ROLE_KEYWORDS)


def make_job_record(company: str, title: str, location: str,
                    url: str, description: str = "") -> dict:
    return {
        "source": "company_page",
        "source_url": url,
        "date_scraped": str(date.today()),
        "date_posted": None,
        "company": company,
        "title": title,
        "location": location,
        "description_raw": description,
        "skills_raw": [],
    }


# ── Per-company scrapers ──────────────────────────────────────────────────────
def scrape_json_api(company: str, config: dict) -> list[dict]:
    """For companies that expose a JSON API endpoint."""
    jobs = []
    try:
        time.sleep(DELAY)
        resp = get_page(config["url"])
        data = resp.json()
        records = data.get(config.get("json_jobs_key", "jobs"), [])
        for r in records:
            title = r.get(config["json_title_key"], "")
            if not title or not is_relevant(title):
                continue
            jobs.append(make_job_record(
                company=company,
                title=title,
                location=r.get(config.get("json_location_key", "location"), ""),
                url=r.get(config.get("json_url_key", "url"), config["url"]),
                description=r.get(config.get("json_description_key", "description"), ""),
            ))
    except Exception as e:
        print(f"  [ERROR] {company} JSON API failed: {e}")
    return jobs


def scrape_html(company: str, config: dict) -> list[dict]:
    """For companies with standard HTML career pages."""
    jobs = []
    try:
        time.sleep(DELAY)
        resp = get_page(config["url"])
        soup = BeautifulSoup(resp.text, "lxml")
        cards = soup.select(config.get("list_selector", ".job"))
        for card in cards:
            title_tag = card.select_one(config.get("title_selector", "h3"))
            location_tag = card.select_one(config.get("location_selector", ".location"))
            link_tag = card.select_one(config.get("link_selector", "a"))
            title = title_tag.get_text(strip=True) if title_tag else ""
            if not title or not is_relevant(title):
                continue
            location = location_tag.get_text(strip=True) if location_tag else ""
            href = link_tag.get("href", "") if link_tag else ""
            url = href if href.startswith("http") else config["url"]
            jobs.append(make_job_record(company=company, title=title,
                                        location=location, url=url))
    except Exception as e:
        print(f"  [ERROR] {company} HTML scrape failed: {e}")
    return jobs


def scrape_playwright(company: str, config: dict) -> list[dict]:
    """
    Playwright-based scraper for JS-heavy pages.
    Only runs if playwright is installed and --playwright flag is passed.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print(f"  [SKIP] {company} requires Playwright. Install: pip install playwright && playwright install chromium")
        return []

    jobs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(config["url"], wait_until="networkidle", timeout=30000)
            time.sleep(2)  # let JS render
            html = page.content()
            soup = BeautifulSoup(html, "lxml")
            # Generic extraction — override per company if needed
            for tag in soup.select("h3, h2, .job-title, .position-title"):
                title = tag.get_text(strip=True)
                if title and is_relevant(title):
                    jobs.append(make_job_record(
                        company=company, title=title,
                        location="India", url=config["url"]
                    ))
        except Exception as e:
            print(f"  [ERROR] {company} Playwright scrape failed: {e}")
        finally:
            browser.close()
    return jobs


# ── Main dispatcher ───────────────────────────────────────────────────────────
def scrape_company(company: str, use_playwright: bool = False) -> list[dict]:
    config = COMPANY_CONFIGS.get(company)
    if not config:
        print(f"[WARN] No config for company: {company}")
        return []

    print(f"[{company}] Scraping {config['url']}")

    if config.get("uses_playwright"):
        if use_playwright:
            return scrape_playwright(company, config)
        else:
            print(f"  [SKIP] {company} requires Playwright. Use --playwright to enable.")
            return []
    elif config.get("format") == "json":
        return scrape_json_api(company, config)
    else:
        return scrape_html(company, config)


def write_jsonl(company: str, jobs: list[dict]) -> Path:
    today = str(date.today())
    out_path = RAW_DIR / f"{company}_{today}.jsonl"
    with open(out_path, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"  → Wrote {len(jobs)} jobs to {out_path}")
    return out_path


# ── CLI ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Collect jobs from company career pages")
    parser.add_argument("--company", default="all", help="Company name or 'all'")
    parser.add_argument("--list", action="store_true", help="List available companies")
    parser.add_argument("--playwright", action="store_true", help="Enable Playwright for JS pages")
    args = parser.parse_args()

    if args.list:
        print("Available companies:")
        for name, cfg in COMPANY_CONFIGS.items():
            pw = "⚡ Playwright" if cfg.get("uses_playwright") else "📄 HTML/JSON"
            print(f"  {name:<15} {pw}")
        return

    companies = list(COMPANY_CONFIGS.keys()) if args.company == "all" else [args.company]

    total = 0
    for company in companies:
        jobs = scrape_company(company, use_playwright=args.playwright)
        if jobs:
            write_jsonl(company, jobs)
            total += len(jobs)

    print(f"\n[Done] Collected {total} jobs across {len(companies)} companies.")


if __name__ == "__main__":
    main()
