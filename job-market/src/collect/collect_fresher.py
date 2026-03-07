"""
collect_fresher.py
Targeted collection of fresher and junior level AI/Data roles in India.
Searches across Naukri and Indeed with fresher-specific queries.

Usage:
    python job-market/src/collect/collect_fresher.py --max 100
"""

import argparse, json, re, time
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "fresher"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# Fresher/junior specific search queries
FRESHER_QUERIES = [
    ("naukri", "data analyst fresher",            "India"),
    ("naukri", "data engineer 0-2 years",         "India"),
    ("naukri", "machine learning fresher",         "India"),
    ("naukri", "junior data scientist",            "India"),
    ("naukri", "python developer fresher",         "India"),
    ("naukri", "business analyst fresher",         "India"),
    ("naukri", "sql developer fresher",            "India"),
    ("naukri", "junior data analyst",              "Bengaluru"),
    ("naukri", "associate data engineer",          "India"),
    ("naukri", "data engineer 1-3 years",          "India"),
    ("indeed", "entry level data engineer india",  "India"),
    ("indeed", "fresher data scientist",           "India"),
    ("indeed", "junior machine learning engineer", "India"),
    ("indeed", "graduate data analyst",            "India"),
    ("indeed", "trainee data engineer",            "India"),
]

# Experience patterns that confirm fresher/junior
FRESHER_EXP = re.compile(
    r"(fresher|0\s*-\s*[123]|0\s*to\s*[123]|entry.?level|graduate|trainee|"
    r"[12]\s*-\s*[23]\s*years?|junior|associate)",
    re.IGNORECASE
)

def is_fresher_junior(exp_raw: str, title: str) -> bool:
    text = (exp_raw or "") + " " + (title or "")
    return bool(FRESHER_EXP.search(text))


def scrape_naukri(query: str, location: str, max_jobs: int, date_scraped: str) -> list[dict]:
    jobs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.route("**/*.{png,jpg,gif,webp,woff,woff2,svg}", lambda r: r.abort())

        q = query.strip().lower().replace(" ", "-")
        l = location.strip().lower().replace(" ", "-")
        url = f"https://www.naukri.com/{q}-jobs-in-{l}"
        print(f"  [Naukri] {url}")

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(3)
            for _ in range(3):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                time.sleep(1.5)
        except Exception as e:
            print(f"    [ERROR] {e}")
            browser.close()
            return jobs

        selectors = [
            "div.srp-jobtuple-wrapper", "article.jobTuple",
            "div[class*='jobTuple']", "div[class*='job-tuple']",
        ]
        cards = []
        for sel in selectors:
            cards = page.query_selector_all(sel)
            if cards:
                break

        for card in cards:
            if len(jobs) >= max_jobs:
                break
            try:
                title, href = "", ""
                for t_sel in ["a.title", "a[class*='title']", "a[href*='job-listings']"]:
                    t_el = card.query_selector(t_sel)
                    if t_el:
                        title = t_el.inner_text().strip()
                        href  = t_el.get_attribute("href") or ""
                        break
                if not title:
                    continue

                company, location_text, exp_raw, salary_raw = "", "", "", None

                for c_sel in ["a.subTitle", "a[class*='comp']", "span[class*='comp']"]:
                    c_el = card.query_selector(c_sel)
                    if c_el:
                        company = c_el.inner_text().strip()
                        break

                for l_sel in ["span[class*='location']", "li[class*='location']"]:
                    l_el = card.query_selector(l_sel)
                    if l_el:
                        location_text = l_el.inner_text().strip()
                        break

                for e_sel in ["span[class*='experience']", "li[class*='exp']"]:
                    e_el = card.query_selector(e_sel)
                    if e_el:
                        exp_raw = e_el.inner_text().strip()
                        break

                for s_sel in ["span[class*='salary']", "li[class*='salary']"]:
                    s_el = card.query_selector(s_sel)
                    if s_el:
                        salary_raw = s_el.inner_text().strip()
                        break

                tags = card.query_selector_all("span[class*='tag'], li[class*='tag']")
                skills_raw = [t.inner_text().strip() for t in tags if t.inner_text().strip()]

                jobs.append({
                    "source":         "naukri_fresher",
                    "source_url":     href if href.startswith("http") else "https://www.naukri.com" + href,
                    "date_scraped":   date_scraped,
                    "date_posted":    None,
                    "company":        company,
                    "title":          title,
                    "location":       location_text,
                    "experience_raw": exp_raw,
                    "salary_raw":     salary_raw,
                    "skills_raw":     skills_raw,
                    "description_raw": "",
                    "employment_type": "full-time",
                    "target_level":   "fresher_junior",
                })
                exp_str = exp_raw or "exp unknown"
                print(f"    [{len(jobs):03d}] {company} -- {title} | {exp_str}")

            except Exception:
                continue

        browser.close()
    return jobs


def scrape_indeed(query: str, location: str, max_jobs: int, date_scraped: str) -> list[dict]:
    jobs = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.route("**/*.{png,jpg,gif,webp,woff,woff2}", lambda r: r.abort())

        url = f"https://in.indeed.com/jobs?q={query.replace(' ', '+')}&l={location.replace(' ', '+')}"
        print(f"  [Indeed] {url}")

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            time.sleep(2)
        except Exception as e:
            print(f"    [ERROR] {e}")
            browser.close()
            return jobs

        try:
            page.wait_for_selector("div.job_seen_beacon, td.resultContent", timeout=8000)
        except PlaywrightTimeout:
            browser.close()
            return jobs

        cards = page.query_selector_all("div.job_seen_beacon")
        for card in cards:
            if len(jobs) >= max_jobs:
                break
            try:
                title_el = card.query_selector("h2.jobTitle span")
                title = title_el.inner_text().strip() if title_el else ""
                if not title:
                    continue

                link_el = card.query_selector("h2.jobTitle a")
                href = link_el.get_attribute("href") if link_el else ""
                url_job = "https://in.indeed.com" + href if href and href.startswith("/") else href or ""

                company_el = card.query_selector("span[data-testid='company-name']")
                company = company_el.inner_text().strip() if company_el else ""

                loc_el = card.query_selector("div[data-testid='text-location']")
                location_text = loc_el.inner_text().strip() if loc_el else ""

                sal_el = card.query_selector("div[data-testid='attribute_snippet_testid']")
                salary_raw = sal_el.inner_text().strip() if sal_el else None

                jobs.append({
                    "source":         "indeed_fresher",
                    "source_url":     url_job,
                    "date_scraped":   date_scraped,
                    "date_posted":    None,
                    "company":        company,
                    "title":          title,
                    "location":       location_text,
                    "experience_raw": "",
                    "salary_raw":     salary_raw,
                    "skills_raw":     [],
                    "description_raw": "",
                    "employment_type": "full-time",
                    "target_level":   "fresher_junior",
                })
                print(f"    [{len(jobs):03d}] {company} -- {title}")
            except Exception:
                continue

        browser.close()
    return jobs


def collect(max_per_query: int = 20) -> list[dict]:
    all_jobs = []
    date_scraped = str(date.today())
    print(f"[Fresher Collector] Running {len(FRESHER_QUERIES)} targeted queries")

    for source, query, location in FRESHER_QUERIES:
        print(f"\n── Query: '{query}' [{source}] ──────────────────")
        if len(all_jobs) >= max_per_query * len(FRESHER_QUERIES):
            break
        if source == "naukri":
            jobs = scrape_naukri(query, location, max_per_query, date_scraped)
        else:
            jobs = scrape_indeed(query, location, max_per_query, date_scraped)
        all_jobs.extend(jobs)
        time.sleep(2)

    print(f"\n[Fresher Collector] Total collected: {len(all_jobs)}")
    return all_jobs


def write_jsonl(jobs: list[dict]) -> Path:
    today = str(date.today())
    out = RAW_DIR / f"fresher_junior_{today}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for job in jobs:
            f.write(json.dumps(job, ensure_ascii=False) + "\n")
    print(f"[Fresher Collector] Wrote {len(jobs)} records -> {out}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--max", type=int, default=20,
                        help="Max jobs per query (default 20 = ~300 total across all queries)")
    args = parser.parse_args()
    jobs = collect(max_per_query=args.max)
    if jobs:
        write_jsonl(jobs)
        print(f"\nNext: python job-market\\src\\process\\process_jobs.py")
    else:
        print("[WARN] No jobs collected.")


if __name__ == "__main__":
    main()
