"""
collect_wellfound.py
Collects AI/ML/Data engineering job postings from Wellfound using Playwright.

Usage:
    python job-market/src/collect/collect_wellfound.py --query "data engineer" --location India --max 50
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[4]
RAW_DIR = REPO_ROOT / "data" / "raw" / "wellfound"
RAW_DIR.mkdir(parents=True, exist_ok=True)

SEARCH_URL = "https://wellfound.com/jobs"


def collect(query: str, location: str = "India", max_jobs: int = 50) -> list[dict]:
    jobs = []
    date_scraped = str(date.today())
    print(f"[Wellfound] Collecting '{query}' in '{location}' (max {max_jobs})")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()

        # Block images/fonts to speed up
        page.route("**/*.{png,jpg,jpeg,gif,webp,woff,woff2}", lambda r: r.abort())

        try:
            page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=30000)
            time.sleep(2)

            # Fill search box
            try:
                page.fill("input[placeholder*='Search'], input[type='search'], input[name='q']", query)
                page.keyboard.press("Enter")
                time.sleep(3)
            except Exception as e:
                print(f"  [WARN] Could not fill search: {e}")

            # Scroll to load more results
            for scroll in range(5):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                time.sleep(1.5)
                if len(jobs) >= max_jobs:
                    break

            # Extract job cards
            html = page.content()

        except Exception as e:
            print(f"  [ERROR] Page load failed: {e}")
            browser.close()
            return jobs

        browser.close()

    # Parse with BeautifulSoup
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "lxml")

    # Try multiple selectors — Wellfound changes their HTML periodically
    cards = (
        soup.select("[data-test='JobListings'] li") or
        soup.select(".job-listing") or
        soup.select("div[class*='styles_jobCard']") or
        soup.select("div[class*='JobListing']")
    )

    print(f"  [INFO] Found {len(cards)} job cards")

    for card in cards:
        if len(jobs) >= max_jobs:
            break

        # Title
        title_tag = (
            card.select_one("a[data-test='JobListingTitle']") or
            card.select_one("h2 a") or
            card.select_one("a[class*='title']") or
            card.select_one("h3")
        )
        title = title_tag.get_text(strip=True) if title_tag else ""
        if not title:
            continue

        # URL
        href = title_tag.get("href", "") if title_tag else ""
        url = ("https://wellfound.com" + href) if href.startswith("/") else href

        # Company
        company_tag = (
            card.select_one("[data-test='StartupResult'] a") or
            card.select_one("a[class*='company']") or
            card.select_one("span[class*='startup']")
        )
        company = company_tag.get_text(strip=True) if company_tag else ""

        # Location
        loc_tags = card.select("[data-test='JobListing__Location'], span[class*='location'], div[class*='location']")
        location_text = " | ".join(t.get_text(strip=True) for t in loc_tags) if loc_tags else ""
        loc_lower = location_text.lower()
        loc_type = "remote" if "remote" in loc_lower else "hybrid" if "hybrid" in loc_lower else "onsite"

        # Salary
        salary_tag = card.select_one("[data-test='JobListing__Compensation'], span[class*='compensation']")
        salary_raw = salary_tag.get_text(strip=True) if salary_tag else None

        # Skills tags
        skill_tags = card.select(".tag, [data-test='JobListing__Tags'] span, span[class*='tag']")
        skills_raw = [t.get_text(strip=True) for t in skill_tags if t.get_text(strip=True)]

        job = {
            "source": "wellfound",
            "source_url": url,
            "date_scraped": date_scraped,
            "date_posted": None,
            "company": company,
            "title": title,
            "location": location_text,
            "location_type": loc_type,
            "salary_raw": salary_raw,
            "skills_raw": skills_raw,
            "description_raw": "",
        }
        jobs.append(job)
        print(f"  [{len(jobs):03d}] {company or '?'} -- {title}")

    print(f"[Wellfound] Collected {len(jobs)} jobs.")
    return jobs


def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"wellfound_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Wellfound] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--location", default="India")
    parser.add_argument("--max", type=int, default=50)
    args = parser.parse_args()

    jobs = collect(args.query, args.location, args.max)
    if jobs:
        write_jsonl(jobs, args.query)
    else:
        print("[WARN] 0 jobs collected.")
        print("  Wellfound may have changed their HTML structure.")
        print("  Check: does https://wellfound.com/jobs load in your browser?")


if __name__ == "__main__":
    main()
