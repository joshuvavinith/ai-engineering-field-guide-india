"""
collect_builtin.py
Collects job postings from Builtin.com — good for product/tech company roles.
Note: Builtin has an India section at builtin.com/jobs

Usage:
    python job-market/src/collect/collect_builtin.py --query "data engineer" --max 50
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "builtin"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://builtin.com"

ROLE_KEYWORDS = [
    "data engineer", "machine learning", "data scientist", "ai engineer",
    "llm", "mlops", "data analyst", "analytics engineer", "genai", "nlp",
    "deep learning", "etl", "bi engineer", "software engineer",
]

def is_relevant(title: str) -> bool:
    return any(kw in title.lower() for kw in ROLE_KEYWORDS)


def collect(query: str, max_jobs: int = 100) -> list[dict]:
    all_jobs = []
    date_scraped = str(date.today())
    print(f"[Builtin] Collecting '{query}' (max {max_jobs})")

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

        # Builtin search URL
        search_url = f"{BASE_URL}/jobs/dev-engineer?search={query.replace(' ', '%20')}"
        print(f"  URL: {search_url}")

        try:
            page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(3)
        except Exception as e:
            print(f"  [ERROR] {e}")
            browser.close()
            return all_jobs

        # Scroll to load more results
        for _ in range(5):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1.5)

        try:
            page.wait_for_selector("div[data-id='job-card'], article[class*='job'], div[class*='JobCard']", timeout=8000)
        except PlaywrightTimeout:
            print("  [WARN] No job cards found.")
            browser.close()
            return all_jobs

        cards = page.query_selector_all("div[data-id='job-card'], article[class*='job'], div[class*='JobCard'], li[class*='job-']")
        print(f"  [INFO] Found {len(cards)} cards")

        for card in cards:
            if len(all_jobs) >= max_jobs:
                break
            try:
                title_el = card.query_selector("h2, h3, a[data-id='job-title'], a[class*='title']")
                title = title_el.inner_text().strip() if title_el else ""
                if not title or not is_relevant(title):
                    continue

                link_el = card.query_selector("a[data-id='job-title'], a[class*='title'], h2 a, h3 a")
                href = link_el.get_attribute("href") if link_el else ""
                url = BASE_URL + href if href and href.startswith("/") else href or ""

                company_el = card.query_selector("span[class*='company'], a[class*='company'], div[class*='company-name']")
                company = company_el.inner_text().strip() if company_el else ""

                location_el = card.query_selector("span[class*='location'], div[class*='location']")
                location = location_el.inner_text().strip() if location_el else ""

                salary_el = card.query_selector("span[class*='salary'], div[class*='salary']")
                salary_raw = salary_el.inner_text().strip() if salary_el else None

                skill_els = card.query_selector_all("span[class*='tag'], li[class*='skill'], span[class*='skill']")
                skills_raw = [s.inner_text().strip() for s in skill_els if s.inner_text().strip()]

                all_jobs.append({
                    "source": "builtin",
                    "source_url": url,
                    "date_scraped": date_scraped,
                    "date_posted": None,
                    "company": company,
                    "title": title,
                    "location": location,
                    "experience_raw": "",
                    "salary_raw": salary_raw,
                    "skills_raw": skills_raw,
                    "description_raw": "",
                    "employment_type": "full-time",
                })
                print(f"  [{len(all_jobs):03d}] {company} -- {title}")
            except Exception:
                continue

        browser.close()

    print(f"[Builtin] Collected {len(all_jobs)} jobs.")
    return all_jobs


def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"builtin_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Builtin] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--max", type=int, default=100)
    args = parser.parse_args()
    jobs = collect(args.query, args.max)
    if jobs:
        write_jsonl(jobs, args.query)


if __name__ == "__main__":
    main()
