"""
collect_hackernews.py
Collects India AI/Data job stories and interview experiences from HackerNews.
Uses the official HN Firebase API — no auth, completely free.

API docs: https://github.com/HackerNews/API
Base URL: https://hacker-news.firebaseio.com/v0/

What we collect:
1. "Ask HN: Who is hiring?" monthly threads — extract India/remote postings
2. "Ask HN: Who wants to be hired?" — India-based candidates (skills snapshot)
3. Job stories (type=job) mentioning India/ML/data
4. Show HN / Ask HN posts about ML engineering, data engineering

Usage:
    python job-market/src/collect/collect_hackernews.py
    python job-market/src/collect/collect_hackernews.py --mode hiring --limit 50
    python job-market/src/collect/collect_hackernews.py --mode all --limit 200
"""

import argparse, json, re, time
from datetime import date, datetime, timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

SCRIPT_DIR    = Path(__file__).resolve().parent
REPO_ROOT     = SCRIPT_DIR.parent.parent.parent
RAW_DIR       = REPO_ROOT / "data" / "raw" / "hackernews"
INTERVIEW_DIR = REPO_ROOT / "interview" / "data" / "research-exports" / "hackernews"
RAW_DIR.mkdir(parents=True, exist_ok=True)
INTERVIEW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://hacker-news.firebaseio.com/v0"
HEADERS  = {"User-Agent": "IndiaAIFieldGuide/1.0 (research, non-commercial)"}

# ── Relevance filters ─────────────────────────────────────────────────────────
INDIA_RE = re.compile(
    r"india|indian|bengaluru|bangalore|hyderabad|pune|delhi|mumbai|chennai|"
    r"remote.*india|india.*remote|₹|\binr\b",
    re.I
)

DATA_ML_RE = re.compile(
    r"data engineer|data scientist|ml engineer|machine learning|"
    r"mlops|llm|genai|generative ai|langchain|rag|"
    r"data analyst|analytics engineer|ai engineer|"
    r"python.*sql|spark|kafka|airflow|dbt|databricks",
    re.I
)

INTERVIEW_RE = re.compile(
    r"interview|hiring process|offer|rejected|rounds|take.?home|"
    r"onsite|technical screen|system design|leetcode|hackerrank",
    re.I
)

# ── API helpers ───────────────────────────────────────────────────────────────
def hn_get(path: str, retries: int = 3) -> dict | list | None:
    url = f"{BASE_URL}/{path}.json"
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=10)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            if attempt == retries - 1:
                return None
            time.sleep(1)
    return None


def fetch_item(item_id: int) -> dict | None:
    return hn_get(f"item/{item_id}")


def fetch_items_parallel(ids: list[int], max_workers: int = 10) -> list[dict]:
    results = []
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(fetch_item, iid): iid for iid in ids}
        for future in as_completed(futures):
            item = future.result()
            if item:
                results.append(item)
    return results


# ── Search HN stories ─────────────────────────────────────────────────────────
def search_hn(query: str, limit: int = 30) -> list[dict]:
    """Use Algolia HN search API (faster than Firebase for search)."""
    try:
        r = requests.get(
            "https://hn.algolia.com/api/v1/search",
            params={
                "query": query,
                "tags":  "story",
                "hitsPerPage": min(limit, 50),
                "numericFilters": f"created_at_i>{int((datetime.utcnow() - timedelta(days=730)).timestamp())}"
            },
            headers=HEADERS,
            timeout=10
        )
        r.raise_for_status()
        hits = r.json().get("hits", [])
        return hits
    except Exception as e:
        print(f"    [Algolia ERROR] {e}")
        return []


def search_hn_comments(query: str, limit: int = 50) -> list[dict]:
    """Search HN comments via Algolia."""
    try:
        r = requests.get(
            "https://hn.algolia.com/api/v1/search",
            params={
                "query": query,
                "tags":  "comment",
                "hitsPerPage": min(limit, 50),
                "numericFilters": f"created_at_i>{int((datetime.utcnow() - timedelta(days=730)).timestamp())}"
            },
            headers=HEADERS,
            timeout=10
        )
        r.raise_for_status()
        return r.json().get("hits", [])
    except Exception as e:
        print(f"    [Algolia comments ERROR] {e}")
        return []


# ── "Who is hiring?" threads ──────────────────────────────────────────────────
def get_whoishiring_threads(limit: int = 6) -> list[dict]:
    """Find recent 'Ask HN: Who is hiring?' monthly threads."""
    hits = search_hn("Ask HN: Who is hiring", limit=limit)
    threads = []
    for h in hits:
        title = h.get("title", "")
        if "who is hiring" in title.lower() and h.get("objectID"):
            threads.append({
                "id":    int(h["objectID"]),
                "title": title,
                "date":  h.get("created_at", "")[:10],
            })
    return threads[:limit]


def extract_india_jobs_from_thread(thread_id: int, thread_title: str) -> list[dict]:
    """Extract top-level comments from a hiring thread that mention India."""
    thread = fetch_item(thread_id)
    if not thread or not thread.get("kids"):
        return []

    comment_ids = thread["kids"][:300]  # top 300 comments
    print(f"    Fetching {len(comment_ids)} comments from '{thread_title}'...")
    comments = fetch_items_parallel(comment_ids, max_workers=15)

    india_jobs = []
    for c in comments:
        text = c.get("text", "") or ""
        # Decode HTML entities
        text = text.replace("&gt;", ">").replace("&lt;", "<").replace("&amp;", "&")
        text = re.sub(r"<[^>]+>", " ", text)  # strip HTML tags

        if not INDIA_RE.search(text):
            continue
        if not DATA_ML_RE.search(text):
            continue

        ts = c.get("time", 0)
        india_jobs.append({
            "id":           c.get("id", ""),
            "type":         "hn_hiring_comment",
            "source":       "hackernews",
            "thread_id":    thread_id,
            "thread_title": thread_title,
            "body":         text[:2000],
            "author":       c.get("by", ""),
            "score":        0,  # HN comments don't have scores
            "url":          f"https://news.ycombinator.com/item?id={c.get('id','')}",
            "created_date": datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
            "date_scraped": str(date.today()),
        })

    return india_jobs


# ── General story search ──────────────────────────────────────────────────────
STORY_QUERIES = [
    "data engineer India interview",
    "machine learning India hiring",
    "ML engineer India",
    "data scientist India interview experience",
    "LLM engineer India",
    "GenAI India job",
    "data engineering India remote",
    "Swiggy Flipkart data engineer",
    "India tech interview data",
    "MLOps India",
]

def collect_stories(limit_per_query: int = 10) -> list[dict]:
    seen, results = set(), []
    for query in STORY_QUERIES:
        hits = search_hn(query, limit=limit_per_query)
        new = 0
        for h in hits:
            hid = h.get("objectID", "")
            if hid in seen:
                continue
            title = h.get("title", "")
            text  = h.get("story_text", "") or ""
            full  = title + " " + text
            if not (INDIA_RE.search(full) or DATA_ML_RE.search(full)):
                continue
            seen.add(hid)
            ts = h.get("created_at_i", 0)
            results.append({
                "id":           hid,
                "type":         "hn_story",
                "source":       "hackernews",
                "title":        title,
                "body":         text[:2000],
                "author":       h.get("author", ""),
                "score":        h.get("points", 0),
                "num_comments": h.get("num_comments", 0),
                "url":          h.get("url") or f"https://news.ycombinator.com/item?id={hid}",
                "hn_url":       f"https://news.ycombinator.com/item?id={hid}",
                "created_date": datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
                "date_scraped": str(date.today()),
            })
            new += 1
        print(f"  '{query}': {len(hits)} hits, {new} relevant")
        time.sleep(0.2)
    return results


# ── Comment search ────────────────────────────────────────────────────────────
COMMENT_QUERIES = [
    "India data engineer interview experience",
    "Swiggy Flipkart interview rounds",
    "India ML engineer salary",
    "data engineer India fresher",
    "India remote data job",
]

def collect_comments(limit_per_query: int = 20) -> list[dict]:
    seen, results = set(), []
    for query in COMMENT_QUERIES:
        hits = search_hn_comments(query, limit=limit_per_query)
        new = 0
        for h in hits:
            hid = h.get("objectID", "")
            if hid in seen:
                continue
            text = h.get("comment_text", "") or ""
            text = re.sub(r"<[^>]+>", " ", text)
            if len(text) < 80:
                continue
            if not (INDIA_RE.search(text) or DATA_ML_RE.search(text)):
                continue
            seen.add(hid)
            ts = h.get("created_at_i", 0)
            results.append({
                "id":           hid,
                "type":         "hn_comment",
                "source":       "hackernews",
                "title":        "",
                "body":         text[:2000],
                "author":       h.get("author", ""),
                "score":        h.get("points", 0),
                "url":          f"https://news.ycombinator.com/item?id={hid}",
                "created_date": datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
                "date_scraped": str(date.today()),
            })
            new += 1
        print(f"  comments '{query}': {len(hits)} hits, {new} relevant")
        time.sleep(0.2)
    return results


# ── Export ────────────────────────────────────────────────────────────────────
def export_insights(all_items: list[dict]):
    interview_items = [
        i for i in all_items
        if INTERVIEW_RE.search(i.get("title","") + " " + i.get("body",""))
    ]
    interview_items.sort(key=lambda x: -x.get("score", 0))

    out = INTERVIEW_DIR / f"hn-interview-experiences-{date.today()}.md"
    lines = [
        "# HackerNews Interview Experiences — India AI/Data",
        "",
        f"Collected {date.today()} via HN Firebase API + Algolia search.",
        f"Total items: {len(all_items)} | Interview-relevant: {len(interview_items)}",
        "",
        "---",
        "",
    ]

    for item in interview_items[:40]:
        title = item.get("title") or f"[{item['type']}]"
        lines += [
            f"## {title}",
            "",
            f"**Score:** {item.get('score',0)} | **Date:** {item.get('created_date','')} | **URL:** {item.get('url','')}",
            "",
        ]
        body = item.get("body","").strip()
        if body:
            lines.append(body[:1500] + ("\n*[truncated]*" if len(body) > 1500 else ""))
        lines += ["", "---", ""]

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[Export] Interview insights → {out.name}")
    return interview_items


def write_jsonl(items: list[dict], tag: str):
    out = RAW_DIR / f"hn_{tag}_{date.today()}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"[Save] {len(items)} {tag} → {out.name}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["hiring","stories","comments","all"], default="all")
    parser.add_argument("--limit", type=int, default=200)
    args = parser.parse_args()

    all_items = []

    # 1. "Who is hiring?" threads — best signal for actual India job postings
    if args.mode in ("hiring", "all"):
        print("\n── Who Is Hiring? threads ─────────────────────────────")
        threads = get_whoishiring_threads(limit=4)
        print(f"  Found {len(threads)} hiring threads")
        for t in threads:
            print(f"  Processing: {t['title']} ({t['date']})")
            jobs = extract_india_jobs_from_thread(t["id"], t["title"])
            print(f"    → {len(jobs)} India data/ML job mentions")
            all_items.extend(jobs)
            time.sleep(0.5)
        if all_items:
            write_jsonl([i for i in all_items if i["type"] == "hn_hiring_comment"], "hiring")

    # 2. General story search
    if args.mode in ("stories", "all"):
        print("\n── Story search ───────────────────────────────────────")
        stories = collect_stories(limit_per_query=15)
        all_items.extend(stories)
        if stories:
            write_jsonl(stories, "stories")

    # 3. Comment search
    if args.mode in ("comments", "all"):
        print("\n── Comment search ─────────────────────────────────────")
        comments = collect_comments(limit_per_query=25)
        all_items.extend(comments)
        if comments:
            write_jsonl(comments, "comments")

    # Export
    if all_items:
        insights = export_insights(all_items)
        print(f"\n── SUMMARY ────────────────────────────────────────────")
        print(f"  Total items:        {len(all_items)}")
        print(f"  Interview-relevant: {len(insights)}")
        print(f"  Raw    → data/raw/hackernews/")
        print(f"  Report → interview/data/research-exports/hackernews/")
    else:
        print("\n[WARN] No data collected.")


if __name__ == "__main__":
    main()
