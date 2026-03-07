"""
collect_reddit.py - Fixed version using correct Arctic Shift API params.

Key fixes vs previous version:
  - Posts: use 'query' param (not 'q') to search title+selftext
  - Comments: use 'body' param (not 'q') to search comment text
  - sort: only 'asc'/'desc' allowed (not 'score')
  - body search only works WITH subreddit param (which we always pass)

Usage:
    python job-market/src/collect/collect_reddit.py
    python job-market/src/collect/collect_reddit.py --mode posts --limit 100
    python job-market/src/collect/collect_reddit.py --subreddit developersIndia
"""

import argparse, json, re, time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT  = SCRIPT_DIR.parent.parent.parent
RAW_DIR    = REPO_ROOT / "data" / "raw" / "reddit"
RAW_DIR.mkdir(parents=True, exist_ok=True)
INTERVIEW_DIR = REPO_ROOT / "interview" / "data" / "research-exports" / "reddit"
INTERVIEW_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://arctic-shift.photon-reddit.com/api"
HEADERS  = {"User-Agent": "IndiaAIFieldGuide/1.0 (research, non-commercial)"}

# (subreddit, query) pairs for posts
POST_TARGETS = [
    ("developersIndia", "data engineer interview"),
    ("developersIndia", "data scientist interview"),
    ("developersIndia", "machine learning interview"),
    ("developersIndia", "ML engineer interview"),
    ("developersIndia", "LLM GenAI engineer"),
    ("developersIndia", "Swiggy interview experience"),
    ("developersIndia", "Flipkart interview experience"),
    ("developersIndia", "Razorpay PhonePe interview"),
    ("developersIndia", "data engineer salary lpa"),
    ("developersIndia", "data scientist salary"),
    ("developersIndia", "fresher data analyst"),
    ("developersIndia", "entry level data engineer"),
    ("indianstartups",  "data engineer hiring"),
    ("indianstartups",  "ML AI engineer"),
    ("cscareerquestions", "data engineer India"),
    ("cscareerquestions", "machine learning India interview"),
    ("dataengineering", "interview experience"),
    ("datascience",     "India interview"),
]

# (subreddit, body_keyword) pairs for comments
COMMENT_TARGETS = [
    ("developersIndia", "data engineer"),
    ("developersIndia", "machine learning"),
    ("developersIndia", "salary lpa"),
    ("developersIndia", "Swiggy Flipkart"),
    ("indianstartups",  "data engineer"),
    ("indianstartups",  "ML engineer"),
]

RELEVANT_RE = re.compile(
    r"india|bengaluru|bangalore|hyderabad|pune|delhi|mumbai|chennai|"
    r"swiggy|flipkart|razorpay|phonepe|cred|zepto|meesho|krutrim|sarvam|"
    r"data engineer|data scientist|ml engineer|machine learning|"
    r"llm|genai|langchain|rag|naukri|lpa|fresher",
    re.I
)


def api_get(endpoint: str, params: dict) -> list[dict]:
    try:
        r = requests.get(f"{BASE_URL}/{endpoint}", params=params,
                         headers=HEADERS, timeout=15)
        if not r.ok:
            print(f"    [HTTP {r.status_code}] {r.text[:150]}")
            return []
        return r.json().get("data", [])
    except Exception as e:
        print(f"    [ERROR] {e}")
        return []


def search_posts(subreddit: str, query: str, limit: int = 25, after: str = None):
    params = {"subreddit": subreddit, "query": query,
              "limit": min(limit, 100), "sort": "desc"}
    if after:
        params["after"] = after
    return api_get("posts/search", params)


def search_comments(subreddit: str, body: str, limit: int = 50, after: str = None):
    # 'body' param requires subreddit or author — we always pass subreddit
    params = {"subreddit": subreddit, "body": body,
              "limit": min(limit, 100), "sort": "desc"}
    if after:
        params["after"] = after
    return api_get("comments/search", params)


def norm_post(p, sub):
    ts = p.get("created_utc", 0)
    return {"id": p.get("id",""), "type": "post", "subreddit": sub,
            "title": p.get("title",""), "body": p.get("selftext",""),
            "author": p.get("author","[deleted]"), "score": p.get("score",0),
            "num_comments": p.get("num_comments",0),
            "url": f"https://reddit.com{p.get('permalink','')}",
            "created_date": datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
            "date_scraped": str(date.today())}


def norm_comment(c, sub):
    ts = c.get("created_utc", 0)
    return {"id": c.get("id",""), "type": "comment", "subreddit": sub,
            "title": "", "body": c.get("body",""),
            "author": c.get("author","[deleted]"), "score": c.get("score",0),
            "num_comments": 0,
            "url": f"https://reddit.com{c.get('permalink','')}",
            "created_date": datetime.utcfromtimestamp(ts).strftime("%Y-%m-%d") if ts else "",
            "date_scraped": str(date.today())}


def collect_posts(limit=200):
    seen, results = set(), []
    after = (datetime.utcnow() - timedelta(days=365)).strftime("%Y-%m-%d")
    for sub, q in POST_TARGETS:
        if len(results) >= limit:
            break
        print(f"  r/{sub} | '{q}'", end=" → ")
        posts = search_posts(sub, q, limit=25, after=after)
        new = 0
        for p in posts:
            pid = p.get("id","")
            if pid in seen:
                continue
            text = p.get("title","") + " " + p.get("selftext","")
            if sub not in ("developersIndia","indianstartups") and not RELEVANT_RE.search(text):
                continue
            seen.add(pid)
            results.append(norm_post(p, sub))
            new += 1
        print(f"{len(posts)} fetched, {new} kept")
        time.sleep(0.4)
    return results


def collect_comments(limit=200):
    seen, results = set(), []
    after = (datetime.utcnow() - timedelta(days=365)).strftime("%Y-%m-%d")
    for sub, q in COMMENT_TARGETS:
        if len(results) >= limit:
            break
        print(f"  r/{sub} | '{q}'", end=" → ")
        comments = search_comments(sub, q, limit=50, after=after)
        new = 0
        for c in comments:
            cid = c.get("id","")
            if cid in seen:
                continue
            body = c.get("body","")
            if len(body) < 50 or body in ("[deleted]","[removed]"):
                continue
            seen.add(cid)
            results.append(norm_comment(c, sub))
            new += 1
        print(f"{len(comments)} fetched, {new} kept")
        time.sleep(0.4)
    return results


INTERVIEW_RE = re.compile(
    r"interview|offer|rejected|salary|lpa|rounds|assessment|take.?home|hired|selected",
    re.I
)

def export_insights(posts, comments):
    items = [i for i in posts + comments
             if INTERVIEW_RE.search(i.get("title","") + " " + i.get("body",""))
             and i.get("score",0) >= 3]
    items.sort(key=lambda x: -x.get("score",0))

    out = INTERVIEW_DIR / f"reddit-interview-experiences-{date.today()}.md"
    lines = [
        "# Reddit Interview Experiences — India AI/Data",
        f"\nCollected {date.today()} via Arctic Shift API.",
        f"Total: {len(items)} posts/comments (score ≥ 3, interview-relevant)\n",
        "---\n",
    ]
    for item in items[:60]:
        title = item["title"] or "Comment"
        lines += [f"## [{item['subreddit']}] {title}\n",
                  f"**Score:** {item['score']} | **Date:** {item['created_date']} | **URL:** {item['url']}\n"]
        body = item.get("body","").strip()
        if body and body not in ("[deleted]","[removed]"):
            lines.append(body[:2000] + ("\n*[truncated]*" if len(body) > 2000 else ""))
        lines += ["\n---\n"]

    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[Export] → {out.name}")
    return items


def write_jsonl(items, tag):
    out = RAW_DIR / f"reddit_{tag}_{date.today()}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"[Save] {len(items)} {tag} → {out.name}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["posts","comments","both"], default="both")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--subreddit", type=str, default=None)
    args = parser.parse_args()

    if args.subreddit:
        global POST_TARGETS, COMMENT_TARGETS
        POST_TARGETS    = [(args.subreddit, q) for _, q in POST_TARGETS]
        COMMENT_TARGETS = [(args.subreddit, q) for _, q in COMMENT_TARGETS]

    posts, comments = [], []

    if args.mode in ("posts","both"):
        print("\n── POSTS ──────────────────────────────────────────────")
        posts = collect_posts(args.limit)
        if posts:
            write_jsonl(posts, "posts")

    if args.mode in ("comments","both"):
        print("\n── COMMENTS ───────────────────────────────────────────")
        comments = collect_comments(args.limit)
        if comments:
            write_jsonl(comments, "comments")

    if posts or comments:
        insights = export_insights(posts, comments)
        print(f"\n── SUMMARY ────────────────────────────────────────────")
        print(f"  Posts:              {len(posts)}")
        print(f"  Comments:           {len(comments)}")
        print(f"  Interview-relevant: {len(insights)}")
        print(f"  Raw    → data/raw/reddit/")
        print(f"  Report → interview/data/research-exports/reddit/")
    else:
        print("\n[WARN] No data. Check: https://status.arctic-shift.photon-reddit.com/")


if __name__ == "__main__":
    main()
