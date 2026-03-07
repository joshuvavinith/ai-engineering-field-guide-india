"""
collect_indeed.py
Collects job postings from Indeed India using Playwright.

Usage:
    python job-market/src/collect/collect_indeed.py --query "data engineer" --location "Bengaluru" --max 50
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "indeed"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://in.indeed.com"

ROLE_KEYWORDS = [
    "data engineer", "machine learning", "data scientist", "ai engineer",
    "llm engineer", "mlops", "data analyst", "analytics engineer",
    "genai", "nlp", "deep learning", "business analyst", "etl", "bi engineer",
]

def is_relevant(title: str) -> bool:
    return any(kw in title.lower() for kw in ROLE_KEYWORDS)


def collect(query: str, location: str = "India", max_jobs: int = 100) -> list[dict]:
    all_jobs = []
    date_scraped = str(date.today())
    print(f"[Indeed] Collecting '{query}' in '{location}' (max {max_jobs})")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.route("**/*.{png,jpg,jpeg,gif,webp,woff,woff2}", lambda r: r.abort())

        start = 0
        while len(all_jobs) < max_jobs:
            url = f"{BASE_URL}/jobs?q={query.replace(' ', '+')}&l={location.replace(' ', '+')}&start={start}"
            print(f"  [Page start={start}] {url}")

            try:
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                time.sleep(2)
            except Exception as e:
                print(f"  [ERROR] {e}")
                break

            # Check for CAPTCHA
            if "captcha" in page.url.lower() or "verify" in page.title().lower():
                print("  [WARN] CAPTCHA detected. Stopping.")
                break

            # Job cards
            try:
                page.wait_for_selector("div.job_seen_beacon, div[class*='jobCard'], td.resultContent", timeout=8000)
            except PlaywrightTimeout:
                print("  [INFO] No job cards found. Stopping.")
                break

            cards = page.query_selector_all("div.job_seen_beacon, div[class*='jobCard']")
            print(f"  [INFO] Found {len(cards)} cards")

            if not cards:
                break

            for card in cards:
                if len(all_jobs) >= max_jobs:
                    break
                try:
                    title_el = card.query_selector("h2.jobTitle span, a.jcs-JobTitle span")
                    title = title_el.inner_text().strip() if title_el else ""
                    if not title or not is_relevant(title):
                        continue

                    link_el = card.query_selector("h2.jobTitle a, a.jcs-JobTitle")
                    href = link_el.get_attribute("href") if link_el else ""
                    url_full = BASE_URL + href if href and href.startswith("/") else href or ""

                    company_el = card.query_selector("span[data-testid='company-name'], span.companyName")
                    company = company_el.inner_text().strip() if company_el else ""

                    location_el = card.query_selector("div[data-testid='text-location'], div.companyLocation")
                    location_text = location_el.inner_text().strip() if location_el else ""

                    salary_el = card.query_selector("div[data-testid='attribute_snippet_testid'], div.salary-snippet")
                    salary_raw = salary_el.inner_text().strip() if salary_el else None

                    date_el = card.query_selector("span[data-testid='myJobsStateDate'], span.date")
                    date_posted = date_el.inner_text().strip() if date_el else None

                    all_jobs.append({
                        "source": "indeed",
                        "source_url": url_full,
                        "date_scraped": date_scraped,
                        "date_posted": date_posted,
                        "company": company,
                        "title": title,
                        "location": location_text,
                        "experience_raw": "",
                        "salary_raw": salary_raw,
                        "skills_raw": [],
                        "description_raw": "",
                        "employment_type": "full-time",
                    })
                    print(f"  [{len(all_jobs):03d}] {company} -- {title}")
                except Exception:
                    continue

            # Next page — Indeed uses start=10, 20, 30...
            next_btn = page.query_selector("a[data-testid='pagination-page-next']")
            if not next_btn:
                print("  [INFO] No next page.")
                break
            start += 10
            time.sleep(2)

        browser.close()

    print(f"[Indeed] Collected {len(all_jobs)} jobs.")
    return all_jobs


def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"indeed_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Indeed] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--location", default="India")
    parser.add_argument("--max", type=int, default=100)
    args = parser.parse_args()
    jobs = collect(args.query, args.location, args.max)
    if jobs:
        write_jsonl(jobs, args.query)
    else:
        print("[WARN] 0 jobs. Indeed may have blocked or changed structure.")


if __name__ == "__main__":
    main()
