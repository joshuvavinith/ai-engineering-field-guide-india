"""
collect_devto.py
Collects India AI/Data engineering articles from Dev.to API.
No auth required for read access. Free.

API docs: https://developers.forem.com/api/v1
Base URL: https://dev.to/api

What we collect:
1. Articles tagged: data-engineering, machinelearning, python, ai, llm, mlops
   filtered for India-relevant content
2. Top articles by tag (sorted by popularity)
3. Author profiles of India-based practitioners

Two outputs:
- Raw JSONL → data/raw/devto/
- Curated MD → interview/data/sources/devto-articles.md (for sources.md)

Usage:
    python job-market/src/collect/collect_devto.py
    python job-market/src/collect/collect_devto.py --tags data-engineering,python --limit 50
"""

import argparse, json, re, time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

SCRIPT_DIR  = Path(__file__).resolve().parent
REPO_ROOT   = SCRIPT_DIR.parent.parent.parent
RAW_DIR     = REPO_ROOT / "data" / "raw" / "devto"
SOURCES_DIR = REPO_ROOT / "interview" / "data" / "sources"
RAW_DIR.mkdir(parents=True, exist_ok=True)
SOURCES_DIR.mkdir(parents=True, exist_ok=True)

BASE_URL = "https://dev.to/api"
HEADERS  = {
    "User-Agent": "IndiaAIFieldGuide/1.0 (research, non-commercial)",
    "Accept": "application/vnd.forem.api-v1+json",
}

# ── Tags to collect ───────────────────────────────────────────────────────────
TAGS = [
    "dataengineering",
    "machinelearning",
    "python",
    "ai",
    "llm",
    "mlops",
    "datascience",
    "analytics",
    "spark",
    "kafka",
    "dbt",
    "generativeai",
    "langchain",
    "rag",
]

# ── India relevance filter ────────────────────────────────────────────────────
INDIA_RE = re.compile(
    r"india|indian|bengaluru|bangalore|hyderabad|pune|delhi|mumbai|chennai|"
    r"swiggy|flipkart|razorpay|phonepe|zomato|meesho|"
    r"naukri|iit|nit|bits pilani|anna university",
    re.I
)

# We also want high-quality technical articles even if not India-specific
QUALITY_THRESHOLD_REACTIONS = 20  # min reactions to include non-India articles
INDIA_THRESHOLD_REACTIONS   = 5   # lower bar for India-specific content


# ── API helpers ───────────────────────────────────────────────────────────────
def get_articles_by_tag(tag: str, page: int = 1, per_page: int = 30) -> list[dict]:
    try:
        r = requests.get(
            f"{BASE_URL}/articles",
            params={"tag": tag, "page": page, "per_page": per_page, "state": "rising"},
            headers=HEADERS,
            timeout=10
        )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"    [ERROR] tag={tag} page={page}: {e}")
        return []


def get_top_articles_by_tag(tag: str, per_page: int = 20) -> list[dict]:
    """Get top articles by reaction count."""
    try:
        r = requests.get(
            f"{BASE_URL}/articles",
            params={"tag": tag, "per_page": per_page, "top": 365},  # top of past year
            headers=HEADERS,
            timeout=10
        )
        r.raise_for_status()
        return r.json()
    except Exception as e:
        print(f"    [ERROR] top tag={tag}: {e}")
        return []


def normalize_article(article: dict) -> dict:
    published = article.get("published_at", "")[:10]
    return {
        "id":              article.get("id", ""),
        "type":            "devto_article",
        "source":          "devto",
        "title":           article.get("title", ""),
        "body":            article.get("description", ""),  # description/excerpt
        "author":          article.get("user", {}).get("username", ""),
        "author_name":     article.get("user", {}).get("name", ""),
        "score":           article.get("public_reactions_count", 0),
        "num_comments":    article.get("comments_count", 0),
        "reading_mins":    article.get("reading_time_minutes", 0),
        "tags":            article.get("tag_list", []),
        "url":             article.get("url", ""),
        "cover_image":     article.get("cover_image", ""),
        "created_date":    published,
        "date_scraped":    str(date.today()),
        "is_india":        bool(INDIA_RE.search(
                               article.get("title","") + " " +
                               article.get("description","") + " " +
                               str(article.get("tag_list",""))
                           )),
    }


# ── Main collection ───────────────────────────────────────────────────────────
def collect(target_tags: list[str], limit_per_tag: int = 30) -> list[dict]:
    seen, results = set(), []

    for tag in target_tags:
        print(f"\n  Tag: #{tag}")

        # Get top articles first
        top = get_top_articles_by_tag(tag, per_page=20)
        recent = get_articles_by_tag(tag, page=1, per_page=limit_per_tag)
        articles = top + recent

        india_count = 0
        quality_count = 0

        for a in articles:
            aid = a.get("id", "")
            if aid in seen:
                continue

            norm = normalize_article(a)
            reactions = norm["score"]

            # Include if: India-relevant with low bar, OR high quality regardless
            include = (
                (norm["is_india"] and reactions >= INDIA_THRESHOLD_REACTIONS) or
                (reactions >= QUALITY_THRESHOLD_REACTIONS)
            )

            if not include:
                continue

            seen.add(aid)
            results.append(norm)
            if norm["is_india"]:
                india_count += 1
            else:
                quality_count += 1

        print(f"    India articles: {india_count} | Quality articles: {quality_count}")
        time.sleep(0.3)

    return results


# ── Export to sources.md format ───────────────────────────────────────────────
def export_sources(articles: list[dict]):
    """
    Export curated articles to interview/data/sources/devto-articles.md
    This feeds into sources.md for the field guide.
    """
    # Sort by reactions desc
    articles_sorted = sorted(articles, key=lambda x: -x["score"])

    # Group by tag
    by_tag = {}
    for a in articles_sorted:
        for tag in a.get("tags", []):
            if tag in TAGS:
                by_tag.setdefault(tag, []).append(a)
                break

    tag_display = {
        "dataengineering": "Data Engineering",
        "machinelearning": "Machine Learning",
        "mlops":           "MLOps",
        "llm":             "LLM / GenAI",
        "generativeai":    "Generative AI",
        "langchain":       "LangChain / RAG",
        "datascience":     "Data Science",
        "python":          "Python",
        "analytics":       "Analytics",
        "spark":           "Apache Spark",
        "kafka":           "Apache Kafka",
        "dbt":             "dbt",
        "rag":             "RAG",
        "ai":              "AI",
    }

    lines = [
        "# Dev.to Articles — India AI/Data Engineering",
        "",
        f"Auto-collected {date.today()} via Dev.to API.",
        f"Total articles: {len(articles_sorted)}",
        f"India-specific: {sum(1 for a in articles_sorted if a['is_india'])}",
        "",
        "---",
        "",
    ]

    # India-specific section first
    india_articles = [a for a in articles_sorted if a["is_india"]]
    if india_articles:
        lines += [
            "## 🇮🇳 India-Specific Articles",
            "",
        ]
        for a in india_articles[:20]:
            tags_str = ", ".join(f"#{t}" for t in a["tags"][:3])
            lines += [
                f"### [{a['title']}]({a['url']})",
                f"**Author:** {a['author_name']} (@{a['author']}) | "
                f"**Reactions:** {a['score']} | **Tags:** {tags_str}",
                f"",
                a["body"][:200] + ("..." if len(a["body"]) > 200 else ""),
                "",
            ]

    # Top articles by tag
    lines += ["---", "", "## Top Articles by Topic", ""]

    for tag, tag_articles in by_tag.items():
        if not tag_articles:
            continue
        display = tag_display.get(tag, tag)
        lines += [f"### {display}", ""]
        for a in tag_articles[:5]:
            india_badge = " 🇮🇳" if a["is_india"] else ""
            lines += [
                f"- **[{a['title']}]({a['url']})**{india_badge}  ",
                f"  {a['author_name']} · {a['score']} reactions · {a['reading_mins']} min read",
                f"  {a['body'][:150]}{'...' if len(a['body']) > 150 else ''}",
                "",
            ]

    out = SOURCES_DIR / f"devto-articles-{date.today()}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\n[Export] Sources → {out.name}")
    return out


def write_jsonl(items: list[dict]):
    out = RAW_DIR / f"devto_articles_{date.today()}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for item in items:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
    print(f"[Save] {len(items)} articles → {out.name}")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tags", type=str, default=None,
                        help="Comma-separated tags (default: all)")
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args()

    target_tags = args.tags.split(",") if args.tags else TAGS

    print(f"\n── Dev.to Article Collector ───────────────────────────")
    print(f"  Tags: {', '.join(target_tags)}")
    print(f"  Limit per tag: {args.limit}")

    articles = collect(target_tags, limit_per_tag=args.limit)

    if articles:
        write_jsonl(articles)
        export_sources(articles)

        india_count = sum(1 for a in articles if a["is_india"])
        print(f"\n── SUMMARY ────────────────────────────────────────────")
        print(f"  Total articles:   {len(articles)}")
        print(f"  India-specific:   {india_count}")
        print(f"  Avg reactions:    {sum(a['score'] for a in articles) // len(articles)}")
        print(f"  Raw    → data/raw/devto/")
        print(f"  Sources → interview/data/sources/devto-articles-{date.today()}.md")
    else:
        print("\n[WARN] No articles collected.")


if __name__ == "__main__":
    main()
