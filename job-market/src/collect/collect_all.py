"""
collect_all.py
Master script — runs all collectors for a given query.

Usage:
    python job-market/src/collect/collect_all.py --query "data engineer" --max 50
    python job-market/src/collect/collect_all.py --query "machine learning engineer" --max 100 --sources naukri indeed glassdoor
    python job-market/src/collect/collect_all.py --list
"""

import argparse
import importlib.util
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

SOURCES = {
    "naukri":    "collect_naukri.py",
    "indeed":    "collect_indeed.py",
    "glassdoor": "collect_glassdoor.py",
    "instahyre": "collect_instahyre.py",
    "unstop":    "collect_unstop.py",
    "builtin":   "collect_builtin.py",
    "linkedin":  "collect_linkedin.py",
    "wellfound": "collect_wellfound.py",
}

# Default max per source (keep LinkedIn low)
DEFAULT_MAX = {
    "naukri": 100, "indeed": 100, "glassdoor": 50,
    "instahyre": 50, "unstop": 50, "builtin": 50,
    "linkedin": 25, "wellfound": 50,
}

def load_collector(source: str):
    path = SCRIPT_DIR / SOURCES[source]
    if not path.exists():
        print(f"  [SKIP] {source}: file not found at {path}")
        return None
    spec = importlib.util.spec_from_file_location(source, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_all(query: str, location: str, sources: list[str], max_jobs: int):
    results = {}
    for source in sources:
        print(f"\n{'='*50}")
        print(f"  Source: {source.upper()}")
        print(f"{'='*50}")
        mod = load_collector(source)
        if not mod:
            continue
        try:
            max_for_source = min(max_jobs, DEFAULT_MAX.get(source, max_jobs))
            # LinkedIn and Instahyre don't use location param
            if source in ("instahyre", "unstop", "builtin", "wellfound"):
                jobs = mod.collect(query=query, max_jobs=max_for_source)
            else:
                jobs = mod.collect(query=query, location=location, max_jobs=max_for_source)

            if jobs:
                mod.write_jsonl(jobs, query)
                results[source] = len(jobs)
            else:
                results[source] = 0
        except Exception as e:
            print(f"  [ERROR] {source} failed: {e}")
            results[source] = 0

    print(f"\n{'='*50}")
    print("  COLLECTION SUMMARY")
    print(f"{'='*50}")
    total = 0
    for source, count in results.items():
        status = "✓" if count > 0 else "✗"
        print(f"  {status}  {source:<15} {count} jobs")
        total += count
    print(f"  {'─'*30}")
    print(f"     {'TOTAL':<15} {total} jobs")
    print(f"\n  Next: python job-market\\src\\process\\process_jobs.py")


def main():
    parser = argparse.ArgumentParser(description="Run all job collectors")
    parser.add_argument("--query", default="data engineer")
    parser.add_argument("--location", default="India")
    parser.add_argument("--max", type=int, default=50)
    parser.add_argument("--sources", nargs="+",
                        choices=list(SOURCES.keys()) + ["all"],
                        default=["naukri", "indeed", "glassdoor", "instahyre"],
                        help="Which sources to collect from")
    parser.add_argument("--list", action="store_true", help="List available sources")
    args = parser.parse_args()

    if args.list:
        print("Available sources:")
        for name, fname in SOURCES.items():
            exists = "✓" if (SCRIPT_DIR / fname).exists() else "✗"
            print(f"  {exists} {name:<15} ({fname})")
        return

    sources = list(SOURCES.keys()) if "all" in args.sources else args.sources
    run_all(args.query, args.location, sources, args.max)


if __name__ == "__main__":
    main()
