"""
collect_glassdoor.py
Collects job postings from Glassdoor India using Playwright.
Bonus: also captures salary ranges and company ratings when available.

Usage:
    python job-market/src/collect/collect_glassdoor.py --query "data engineer" --location "India" --max 50
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "glassdoor"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://www.glassdoor.co.in"

ROLE_KEYWORDS = [
    "data engineer", "machine learning", "data scientist", "ai engineer",
    "llm", "mlops", "data analyst", "analytics engineer", "genai", "nlp",
    "deep learning", "etl", "bi engineer", "software engineer", "backend",
]

def is_relevant(title: str) -> bool:
    return any(kw in title.lower() for kw in ROLE_KEYWORDS)


def collect(query: str, location: str = "India", max_jobs: int = 100) -> list[dict]:
    all_jobs = []
    date_scraped = str(date.today())
    print(f"[Glassdoor] Collecting '{query}' in '{location}' (max {max_jobs})")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 900},
        )
        page = context.new_page()
        page.route("**/*.{png,jpg,jpeg,gif,webp,woff,woff2}", lambda r: r.abort())

        # Build search URL
        q = query.replace(" ", "-")
        l = location.replace(" ", "-")
        search_url = f"{BASE_URL}/Job/{l}-{q}-jobs-SRCH_IL.0,5_IN115_KO6,18.htm"
        print(f"  URL: {search_url}")

        try:
            page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(3)
        except Exception as e:
            print(f"  [ERROR] {e}")
            browser.close()
            return all_jobs

        # Handle cookie/login modal if present
        try:
            close_btn = page.query_selector("button[alt='Close'], div[alt='Close'], span[class*='modal-close']")
            if close_btn:
                close_btn.click()
                time.sleep(1)
        except Exception:
            pass

        # Scroll and collect across pages
        page_num = 1
        while len(all_jobs) < max_jobs:
            try:
                page.wait_for_selector("li[class*='JobsList_jobListItem'], article[class*='job-listing']", timeout=8000)
            except PlaywrightTimeout:
                print(f"  [INFO] No job cards on page {page_num}. Stopping.")
                break

            cards = page.query_selector_all("li[class*='JobsList_jobListItem'], article[class*='job-listing'], div[data-test='jobListing']")
            print(f"  [Page {page_num}] Found {len(cards)} cards")

            if not cards:
                break

            for card in cards:
                if len(all_jobs) >= max_jobs:
                    break
                try:
                    title_el = card.query_selector("a[data-test='job-title'], div[class*='job-title'], span[class*='JobCard_jobTitle']")
                    title = title_el.inner_text().strip() if title_el else ""
                    if not title or not is_relevant(title):
                        continue

                    href = title_el.get_attribute("href") if title_el else ""
                    url = BASE_URL + href if href and href.startswith("/") else href or ""

                    company_el = card.query_selector("span[class*='EmployerProfile_compactEmployerName'], div[class*='employer-name'], span[data-test='employer-name']")
                    company = company_el.inner_text().strip() if company_el else ""

                    location_el = card.query_selector("div[class*='JobCard_location'], span[data-test='emp-location']")
                    location_text = location_el.inner_text().strip() if location_el else ""

                    salary_el = card.query_selector("div[class*='JobCard_salaryEstimate'], span[data-test='detailSalary']")
                    salary_raw = salary_el.inner_text().strip() if salary_el else None

                    rating_el = card.query_selector("span[class*='rating'], div[class*='rating']")
                    rating = rating_el.inner_text().strip() if rating_el else None

                    all_jobs.append({
                        "source": "glassdoor",
                        "source_url": url,
                        "date_scraped": date_scraped,
                        "date_posted": None,
                        "company": company,
                        "title": title,
                        "location": location_text,
                        "experience_raw": "",
                        "salary_raw": salary_raw,
                        "company_rating": rating,
                        "skills_raw": [],
                        "description_raw": "",
                        "employment_type": "full-time",
                    })
                    print(f"  [{len(all_jobs):03d}] {company} -- {title} | {salary_raw or 'no salary'}")
                except Exception:
                    continue

            # Next page
            next_btn = page.query_selector("button[data-test='pagination-next'], a[class*='nextButton']")
            if not next_btn or len(all_jobs) >= max_jobs:
                break
            next_btn.click()
            time.sleep(2)
            page_num += 1

        browser.close()

    print(f"[Glassdoor] Collected {len(all_jobs)} jobs.")
    return all_jobs


def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"glassdoor_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Glassdoor] Wrote {len(jobs)} records -> {out}")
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


if __name__ == "__main__":
    main()
