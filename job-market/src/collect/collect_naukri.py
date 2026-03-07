"""
collect_naukri.py - Fixed version with updated URL and selectors.
Usage:
    python job-market/src/collect/collect_naukri.py --query "data engineer" --location "Bengaluru" --max 50
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "naukri"
RAW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://www.naukri.com"

ROLE_KEYWORDS = [
    "data engineer", "machine learning", "data scientist", "ai engineer",
    "llm", "mlops", "data analyst", "analytics engineer", "genai", "nlp",
    "deep learning", "business analyst", "etl", "bi engineer", "software engineer",
]

def is_relevant(title: str) -> bool:
    return any(kw in title.lower() for kw in ROLE_KEYWORDS)


def collect(query: str, location: str = "India", max_jobs: int = 100) -> list[dict]:
    all_jobs = []
    date_scraped = str(date.today())
    print(f"[Naukri] Collecting '{query}' in '{location}' (max {max_jobs})")

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.route("**/*.{png,jpg,jpeg,gif,webp,woff,woff2,svg}", lambda r: r.abort())

        # Naukri search URL format
        q = query.strip().lower().replace(" ", "-")
        l = location.strip().lower().replace(" ", "-")
        url = f"{BASE_URL}/{q}-jobs-in-{l}?k={query.replace(' ', '%20')}&l={location.replace(' ', '%20')}"
        print(f"  URL: {url}")

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(3)
        except Exception as e:
            print(f"  [ERROR] {e}")
            browser.close()
            return all_jobs

        # Check for CAPTCHA
        if "captcha" in page.url.lower():
            print("  [WARN] CAPTCHA detected.")
            browser.close()
            return all_jobs

        # Scroll to load all results
        for _ in range(4):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            time.sleep(1.5)

        # Try all known Naukri card selectors
        selectors = [
            "div.srp-jobtuple-wrapper",
            "article.jobTuple",
            "div[class*='jobTuple']",
            "div[class*='job-tuple']",
            "li.jobTupleHeader",
            "div[type='tuple']",
        ]

        cards = []
        for sel in selectors:
            cards = page.query_selector_all(sel)
            if cards:
                print(f"  [INFO] Found {len(cards)} cards with selector: {sel}")
                break

        if not cards:
            # Debug: print page title and a snippet
            print(f"  [DEBUG] Page title: {page.title()}")
            print(f"  [DEBUG] URL after load: {page.url}")
            # Try to get any job-like elements
            cards = page.query_selector_all("a[href*='naukri.com/job-listings']")
            print(f"  [DEBUG] Found {len(cards)} job links as fallback")

        for card in cards:
            if len(all_jobs) >= max_jobs:
                break
            try:
                # Title - try multiple selectors
                title = ""
                for t_sel in ["a.title", "a[class*='title']", ".jobTupleHeader a", "a[href*='job-listings']"]:
                    t_el = card.query_selector(t_sel)
                    if t_el:
                        title = t_el.inner_text().strip()
                        href = t_el.get_attribute("href") or ""
                        break

                if not title or not is_relevant(title):
                    continue

                url_job = href if href.startswith("http") else BASE_URL + href

                # Company
                company = ""
                for c_sel in ["a.subTitle", "a[class*='comp']", "span[class*='comp']", ".companyInfo a"]:
                    c_el = card.query_selector(c_sel)
                    if c_el:
                        company = c_el.inner_text().strip()
                        break

                # Location
                location_text = ""
                for l_sel in ["span[class*='location']", "li[class*='location']", ".location span"]:
                    l_el = card.query_selector(l_sel)
                    if l_el:
                        location_text = l_el.inner_text().strip()
                        break

                # Experience
                exp = ""
                for e_sel in ["span[class*='experience']", "li[class*='exp']", ".experience span"]:
                    e_el = card.query_selector(e_sel)
                    if e_el:
                        exp = e_el.inner_text().strip()
                        break

                # Salary
                salary = None
                for s_sel in ["span[class*='salary']", "li[class*='salary']", ".salary span"]:
                    s_el = card.query_selector(s_sel)
                    if s_el:
                        salary = s_el.inner_text().strip()
                        break

                # Skills/tags
                tag_els = card.query_selector_all("span[class*='tag'], li[class*='tag'], .tags li")
                skills_raw = [t.inner_text().strip() for t in tag_els if t.inner_text().strip()]

                # Posted date
                date_el = card.query_selector("span[class*='date'], time, .date")
                date_posted = date_el.inner_text().strip() if date_el else None

                all_jobs.append({
                    "source": "naukri",
                    "source_url": url_job,
                    "date_scraped": date_scraped,
                    "date_posted": date_posted,
                    "company": company,
                    "title": title,
                    "location": location_text,
                    "experience_raw": exp,
                    "salary_raw": salary,
                    "skills_raw": skills_raw,
                    "description_raw": "",
                    "employment_type": "full-time",
                })
                print(f"  [{len(all_jobs):03d}] {company} -- {title}")

            except Exception:
                continue

        browser.close()

    print(f"[Naukri] Collected {len(all_jobs)} jobs.")
    return all_jobs


def write_jsonl(jobs: list[dict], query: str) -> Path:
    today = str(date.today())
    slug = re.sub(r"[^a-z0-9]+", "_", query.lower())
    out = RAW_DIR / f"naukri_{slug}_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Naukri] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--location", default="Bengaluru")
    parser.add_argument("--max", type=int, default=100)
    args = parser.parse_args()
    jobs = collect(args.query, args.location, args.max)
    if jobs:
        write_jsonl(jobs, args.query)


if __name__ == "__main__":
    main()
