"""
collect_linkedin.py
Best-effort LinkedIn job scraper using Playwright.

⚠️  IMPORTANT: LinkedIn actively blocks scrapers.
    - Use a real browser profile (--profile flag) for best results
    - Keep requests very slow (built-in delays)
    - Do NOT run at high volume — LinkedIn will block your IP/account
    - For research use only

Usage:
    python job-market/src/collect/collect_linkedin.py --query "data engineer" --location "India" --max 25
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "linkedin"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://www.linkedin.com"

ROLE_KEYWORDS = [
    "data engineer", "machine learning", "data scientist", "ai engineer",
    "llm", "mlops", "data analyst", "analytics engineer", "genai", "nlp",
    "deep learning", "etl", "bi engineer", "software engineer",
]

def is_relevant(title: str) -> bool:
    return any(kw in title.lower() for kw in ROLE_KEYWORDS)


def collect(query: str, location: str = "India", max_jobs: int = 25) -> list[dict]:
    """
    Scrape LinkedIn jobs. Works on the public job search page (no login required
    for basic listing data). Login required for full descriptions.
    Max 25 recommended to avoid rate limiting.
    """
    all_jobs = []
    date_scraped = str(date.today())
    print(f"[LinkedIn] Collecting '{query}' in '{location}' (max {max_jobs})")
    print(f"[LinkedIn] Note: LinkedIn blocks aggressively. Expect partial results.")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            # Mimic real browser
            extra_http_headers={
                "Accept-Language": "en-US,en;q=0.9",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            }
        )
        page = context.new_page()

        # Use LinkedIn public jobs search (no login needed)
        search_url = (
            f"{BASE_URL}/jobs/search/"
            f"?keywords={query.replace(' ', '%20')}"
            f"&location={location.replace(' ', '%20')}"
            f"&f_TPR=r2592000"  # last 30 days
        )
        print(f"  URL: {search_url}")

        try:
            page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(4)  # longer delay for LinkedIn
        except Exception as e:
            print(f"  [ERROR] {e}")
            browser.close()
            return all_jobs

        # Check if blocked or redirected to login
        if "authwall" in page.url or "login" in page.url:
            print("  [WARN] LinkedIn is requiring login. Trying guest view...")
            try:
                # Try to dismiss
                page.goto(search_url + "&trk=public_jobs_jobs-search-bar_search-submit", timeout=20000)
                time.sleep(3)
            except Exception:
                pass

        # Scroll to load more
        for _ in range(4):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(2)

        try:
            page.wait_for_selector(
                "ul.jobs-search__results-list li, div.base-card, div[class*='job-search-card']",
                timeout=10000
            )
        except PlaywrightTimeout:
            print("  [WARN] No job cards found. LinkedIn may have blocked this request.")
            browser.close()
            return all_jobs

        cards = page.query_selector_all(
            "ul.jobs-search__results-list li, div.base-card, div[class*='job-search-card']"
        )
        print(f"  [INFO] Found {len(cards)} cards")

        for card in cards:
            if len(all_jobs) >= max_jobs:
                break
            try:
                title_el = card.query_selector(
                    "h3.base-search-card__title, h3[class*='title'], span[class*='title']"
                )
                title = title_el.inner_text().strip() if title_el else ""
                if not title or not is_relevant(title):
                    continue

                link_el = card.query_selector("a.base-card__full-link, a[class*='base-card']")
                url = link_el.get_attribute("href") if link_el else ""

                company_el = card.query_selector(
                    "h4.base-search-card__subtitle a, span[class*='company-name'], a[class*='company']"
                )
                company = company_el.inner_text().strip() if company_el else ""

                location_el = card.query_selector(
                    "span.job-search-card__location, div[class*='location']"
                )
                location_text = location_el.inner_text().strip() if location_el else ""

                date_el = card.query_selector("time, span[class*='date']")
                date_posted = date_el.get_attribute("datetime") or date_el.inner_text().strip() if date_el else None

                all_jobs.append({
                    "source": "linkedin",
                    "source_url": url or "",
                    "date_scraped": date_scraped,
                    "date_posted": date_posted,
                    "company": company,
                    "title": title,
                    "location": location_text,
                    "experience_raw": "",
                    "salary_raw": None,
                    "skills_raw": [],
                    "description_raw": "",
                    "employment_type": "full-time",
                })
                print(f"  [{len(all_jobs):03d}] {company} -- {title}")

                time.sleep(0.5)  # extra polite for LinkedIn

            except Exception:
                continue

        browser.close()

    print(f"[LinkedIn] Collected {len(all_jobs)} jobs.")
    if len(all_jobs) == 0:
        print("  Tip: LinkedIn blocks headless browsers aggressively.")
        print("  Try running with a smaller --max value or later.")
    return all_jobs


def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"linkedin_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[LinkedIn] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--location", default="India")
    parser.add_argument("--max", type=int, default=25,
                        help="Keep low (<=25) to avoid LinkedIn blocks")
    args = parser.parse_args()
    jobs = collect(args.query, args.location, args.max)
    if jobs:
        write_jsonl(jobs, args.query)


if __name__ == "__main__":
    main()
