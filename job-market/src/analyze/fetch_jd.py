"""
fetch_jd.py
Fetches full job descriptions for jobs that only have card-level data.
Visits each source_url and extracts the full JD text.

Run after process_jobs.py:
    python job-market/src/analyze/fetch_jd.py
    python job-market/src/analyze/fetch_jd.py --limit 50  # test with 50 first
"""

import json, re, time
from pathlib import Path
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout
import pandas as pd
from tqdm import tqdm

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent
PROCESSED_DIR = REPO_ROOT / "data" / "processed"
CACHE_DIR = PROCESSED_DIR / "jd_cache"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# â”€â”€ Per-source JD selectors â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
SOURCE_SELECTORS = {
    "naukri": {
        "description": [
            "div.styles_JDC__dang-inner-html__h0K4t",
            "div[class*='job-desc']",
            "div[class*='jd-desc']",
            "section.styles_job-desc-container__txpYf",
            "div.jobDescriptionText",
        ],
        "experience": ["div[class*='exp'] span", "span[class*='experience']"],
        "skills":     ["div[class*='key-skill'] a", "a[class*='chip']"],
        "salary":     ["div[class*='salary'] span", "span[class*='salary']"],
    },
    "naukri_fresher": {
        "description": [
            "div.styles_JDC__dang-inner-html__h0K4t",
            "div[class*='job-desc']",
            "section.styles_job-desc-container__txpYf",
        ],
        "experience": ["div[class*='exp'] span"],
        "skills":     ["div[class*='key-skill'] a", "a[class*='chip']"],
        "salary":     ["span[class*='salary']"],
    },
    "indeed": {
        "description": [
            "div#jobDescriptionText",
            "div.jobsearch-jobDescriptionText",
            "div[class*='jobDescription']",
        ],
        "experience": [],
        "skills":     [],
        "salary":     ["div[id*='salaryInfoAndJobType'] span"],
    },
    "indeed_fresher": {
        "description": ["div#jobDescriptionText", "div.jobsearch-jobDescriptionText"],
        "experience": [],
        "skills":     [],
        "salary":     [],
    },
    "glassdoor": {
        "description": [
            "div.JobDetails_jobDescription__uW_fK",
            "div[class*='jobDescriptionContent']",
            "div[class*='desc']",
        ],
        "experience": [],
        "skills":     [],
        "salary":     ["span[class*='salary']"],
    },
    "adzuna": {
        "description": [
            "section.adp-body",
            "div[class*='job-description']",
            "div[class*='description']",
        ],
        "experience": [],
        "skills":     [],
        "salary":     [],
    },
}

DEFAULT_SELECTORS = {
    "description": [
        "div[class*='description']", "div[class*='job-desc']",
        "section[class*='description']", "article", "main",
    ],
    "experience": ["span[class*='experience']", "div[class*='exp']"],
    "skills":     ["span[class*='skill']", "div[class*='skill']"],
    "salary":     ["span[class*='salary']", "div[class*='salary']"],
}


def cache_path(job_id: str) -> Path:
    return CACHE_DIR / f"{job_id}.json"

def load_cache(job_id: str) -> dict | None:
    p = cache_path(job_id)
    if p.exists():
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return None

def save_cache(job_id: str, data: dict):
    with open(cache_path(job_id), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


def extract_text(page, selectors: list[str]) -> str:
    for sel in selectors:
        try:
            el = page.query_selector(sel)
            if el:
                text = el.inner_text()
                if text and len(text.strip()) > 50:
                    return text.strip()
        except Exception:
            continue
    return ""


def fetch_single_jd(browser, row: pd.Series) -> dict:
    """Fetch full JD for a single job. Returns dict with description, skills, exp, salary."""
    job_id = row["job_id"]
    url    = row.get("source_url", "")
    source = row.get("source", "")

    # Check cache first
    cached = load_cache(job_id)
    if cached:
        return cached

    if not url or url == "nan" or not url.startswith("http"):
        return {}

    selectors = SOURCE_SELECTORS.get(source, DEFAULT_SELECTORS)
    result = {}

    try:
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
            viewport={"width": 1280, "height": 800},
        )
        page = context.new_page()
        page.route("**/*.{png,jpg,gif,webp,woff,woff2,svg,mp4}", lambda r: r.abort())

        page.goto(url, wait_until="domcontentloaded", timeout=20000)
        time.sleep(1.5)

        # Extract description
        desc = extract_text(page, selectors.get("description", DEFAULT_SELECTORS["description"]))
        if desc:
            result["description_raw"] = desc
            result["description_clean"] = re.sub(r"\s+", " ", desc).strip()

        # Extract experience if missing
        if not row.get("experience_raw"):
            exp = extract_text(page, selectors.get("experience", []))
            if exp:
                result["experience_raw"] = exp

        # Extract skills if missing
        existing_skills = []
        try:
            existing_skills = json.loads(row.get("skills_raw", "[]") or "[]")
        except Exception:
            pass

        if not existing_skills:
            skill_tags = page.query_selector_all(
                ", ".join(selectors.get("skills", DEFAULT_SELECTORS["skills"]))
            )
            skills = [t.inner_text().strip() for t in skill_tags if t.inner_text().strip()]
            if skills:
                result["skills_raw"] = json.dumps(skills[:20])

        # Extract salary if missing
        if not row.get("salary_raw"):
            salary = extract_text(page, selectors.get("salary", DEFAULT_SELECTORS["salary"]))
            if salary and len(salary) < 100:
                result["salary_raw"] = salary

        context.close()

    except PlaywrightTimeout:
        pass
    except Exception as e:
        pass

    if result:
        save_cache(job_id, result)

    return result


def run(input_path: Path, limit: int = None) -> pd.DataFrame:
    print(f"[FetchJD] Reading {input_path}")
    df = pd.read_parquet(input_path)

    # Target: jobs with empty descriptions AND (unknown seniority OR "other" role)
    needs_fetch = df[
        (~df["is_duplicate"]) &
        (df["description_clean"].str.strip().str.len() < 50) &
        (df["source_url"].str.startswith("http", na=False))
    ].copy()

    print(f"[FetchJD] Jobs needing full JD fetch: {len(needs_fetch)}")

    if limit:
        needs_fetch = needs_fetch.head(limit)
        print(f"[FetchJD] Limited to {limit} for this run")

    if needs_fetch.empty:
        print("[FetchJD] Nothing to fetch.")
        return df

    # Count cached
    already_cached = sum(1 for jid in needs_fetch["job_id"] if load_cache(jid))
    print(f"[FetchJD] Already cached: {already_cached}/{len(needs_fetch)}")

    fetched = 0
    failed  = 0

    with sync_playwright() as p:
        # Naukri needs headless=False, others headless=True
        naukri_rows = needs_fetch[needs_fetch["source"].str.contains("naukri", na=False)]
        other_rows  = needs_fetch[~needs_fetch["source"].str.contains("naukri", na=False)]

        # Fetch non-Naukri first (headless)
        if not other_rows.empty:
            browser = p.chromium.launch(headless=True)
            for _, row in tqdm(other_rows.iterrows(), total=len(other_rows), desc="Fetching (headless)"):
                result = fetch_single_jd(browser, row)
                if result:
                    for col, val in result.items():
                        if col in df.columns:
                            df.loc[df["job_id"] == row["job_id"], col] = val
                    fetched += 1
                else:
                    failed += 1
                time.sleep(0.8)
            browser.close()

        # Fetch Naukri (visible browser)
        if not naukri_rows.empty:
            print(f"\n[FetchJD] Fetching {len(naukri_rows)} Naukri JDs (visible browser)...")
            browser = p.chromium.launch(headless=False)
            for _, row in tqdm(naukri_rows.iterrows(), total=len(naukri_rows), desc="Fetching Naukri"):
                result = fetch_single_jd(browser, row)
                if result:
                    for col, val in result.items():
                        if col in df.columns:
                            df.loc[df["job_id"] == row["job_id"], col] = val
                    fetched += 1
                else:
                    failed += 1
                time.sleep(1.0)
            browser.close()

    print(f"\n[FetchJD] Fetched: {fetched} | Failed/skipped: {failed}")

    # Save
    df.to_parquet(input_path, index=False)
    df.to_csv(input_path.with_suffix(".csv"), index=False)
    print(f"[FetchJD] Saved -> {input_path}")
    print(f"\nNext: python job-market\\src\\analyze\\enrich_jobs.py")
    return df


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(PROCESSED_DIR / "jobs_with_skills.parquet"))
    parser.add_argument("--limit", type=int, default=None,
                        help="Limit number of JDs to fetch (useful for testing)")
    args = parser.parse_args()

    path = Path(args.input)
    if not path.exists():
        path = PROCESSED_DIR / "jobs.parquet"
    if not path.exists():
        print("[ERROR] No processed data. Run process_jobs.py first.")
        return

    run(path, limit=args.limit)


if __name__ == "__main__":
    main()

