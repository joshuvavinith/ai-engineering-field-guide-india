"""
generate_job_descriptions.py
Generates interview/data/job-descriptions/india-companies.yaml from real scraped jobs.

Groups jobs by company, aggregates skills, experience, seniority, interview signals
from Reddit data if available.

Usage:
    python job-market/src/analyze/generate_job_descriptions.py
"""

import json, re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
import yaml

SCRIPT_DIR    = Path(__file__).resolve().parent
REPO_ROOT     = SCRIPT_DIR.parent.parent.parent
PROCESSED     = REPO_ROOT / "data" / "processed"
REDDIT_DIR    = REPO_ROOT / "interview" / "data" / "research-exports" / "reddit"
OUT_DIR       = REPO_ROOT / "interview" / "data" / "job-descriptions"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ── Known company metadata (type, blog, notes) ────────────────────────────────
COMPANY_META = {
    # Unicorns — full names first (longer match wins via sorted order)
    "swiggy":                    {"type": "unicorn",  "blog": "https://bytes.swiggy.com"},
    "flipkart":                  {"type": "unicorn",  "blog": "https://tech.flipkart.com"},
    "razorpay":                  {"type": "unicorn",  "blog": "https://engineering.razorpay.com"},
    "phonepe":                   {"type": "unicorn",  "blog": "https://tech.phonepe.com"},
    "phone pe":                  {"type": "unicorn",  "blog": "https://tech.phonepe.com"},
    "cred":                      {"type": "unicorn",  "blog": "https://engineering.cred.club"},
    "zepto":                     {"type": "unicorn",  "blog": "https://engineering.zepto.com"},
    "meesho":                    {"type": "unicorn",  "blog": "https://medium.com/meesho-tech"},
    "groww":                     {"type": "unicorn",  "blog": "https://tech.groww.in"},
    "dream11":                   {"type": "unicorn",  "blog": "https://medium.com/dream11-tech"},
    "paytm":                     {"type": "unicorn",  "blog": "https://medium.com/paytm-tech"},
    "zomato":                    {"type": "unicorn",  "blog": "https://www.zomato.com/blog/technology"},
    "byju":                      {"type": "unicorn",  "blog": ""},
    "nykaa":                     {"type": "unicorn",  "blog": ""},
    "urban company":             {"type": "unicorn",  "blog": ""},
    "lenskart":                  {"type": "unicorn",  "blog": ""},
    "ola cabs":                  {"type": "unicorn",  "blog": ""},
    # Service companies — full names BEFORE short keys to avoid false positives
    "tata consultancy services": {"type": "service",  "blog": ""},
    "tata consultancy":          {"type": "service",  "blog": ""},
    "tcs":                       {"type": "service",  "blog": ""},
    "infosys bpm":               {"type": "service",  "blog": ""},
    "infosys":                   {"type": "service",  "blog": "https://www.infosys.com/blogs"},
    "wipro":                     {"type": "service",  "blog": ""},
    "hcltech":                   {"type": "service",  "blog": ""},
    "hcl technologies":          {"type": "service",  "blog": ""},
    "cognizant technology":      {"type": "service",  "blog": ""},
    "cognizant":                 {"type": "service",  "blog": ""},
    "accenture":                 {"type": "service",  "blog": ""},
    "capgemini":                 {"type": "service",  "blog": ""},
    "mphasis":                   {"type": "service",  "blog": ""},
    "hexaware":                  {"type": "service",  "blog": ""},
    "ltimindtree":               {"type": "service",  "blog": ""},
    "lti mindtree":              {"type": "service",  "blog": ""},
    "tech mahindra":             {"type": "service",  "blog": ""},
    "birlasoft":                 {"type": "service",  "blog": ""},
    "persistent systems":        {"type": "service",  "blog": ""},
    "zensar":                    {"type": "service",  "blog": ""},
    # GCCs
    "walmart global tech":       {"type": "gcc",      "blog": "https://medium.com/walmartglobaltech"},
    "walmart":                   {"type": "gcc",      "blog": "https://medium.com/walmartglobaltech"},
    "jpmorgan chase":            {"type": "gcc",      "blog": ""},
    "jpmorgan":                  {"type": "gcc",      "blog": ""},
    "jp morgan":                 {"type": "gcc",      "blog": ""},
    "goldman sachs":             {"type": "gcc",      "blog": ""},
    "goldman":                   {"type": "gcc",      "blog": ""},
    "hsbc":                      {"type": "gcc",      "blog": ""},
    "barclays":                  {"type": "gcc",      "blog": ""},
    "deutsche bank":             {"type": "gcc",      "blog": ""},
    "target corporation":        {"type": "gcc",      "blog": "https://tech.target.com"},
    "microsoft":                 {"type": "gcc",      "blog": "https://blogs.microsoft.com"},
    "deloitte":                  {"type": "gcc",      "blog": ""},
    "ernst & young":             {"type": "gcc",      "blog": ""},
    "kpmg":                      {"type": "gcc",      "blog": ""},
    "pwc":                       {"type": "gcc",      "blog": ""},
    "bosch":                     {"type": "gcc",      "blog": ""},
    "siemens":                   {"type": "gcc",      "blog": ""},
    "sap":                       {"type": "gcc",      "blog": ""},
    "oracle":                    {"type": "gcc",      "blog": ""},
    "cisco":                     {"type": "gcc",      "blog": ""},
    "qualcomm":                  {"type": "gcc",      "blog": ""},
    "samsung":                   {"type": "gcc",      "blog": ""},
    "shell":                     {"type": "gcc",      "blog": ""},
    "novartis":                  {"type": "gcc",      "blog": ""},
    "exl service":               {"type": "service",  "blog": ""},
    "exl":                       {"type": "service",  "blog": ""},
    "virtusa":                   {"type": "service",  "blog": ""},
    "cgi":                       {"type": "service",  "blog": ""},
    "dxc technology":            {"type": "service",  "blog": ""},
    "niit":                      {"type": "service",  "blog": ""},
    "genpact":                   {"type": "service",  "blog": ""},
    "wns":                       {"type": "service",  "blog": ""},
    "firstsource":               {"type": "service",  "blog": ""},
    # FAANG
    "google":                    {"type": "faang",    "blog": "https://ai.googleblog.com"},
    "amazon":                    {"type": "faang",    "blog": "https://developer.amazon.com/blogs"},
    "meta platforms":            {"type": "faang",    "blog": "https://engineering.fb.com"},
    "apple":                     {"type": "faang",    "blog": ""},
    # Startups
    "krutrim":                   {"type": "startup",  "blog": "https://krutrim.com/blog"},
    "sarvam":                    {"type": "startup",  "blog": "https://www.sarvam.ai/blog"},
    "yellow.ai":                 {"type": "startup",  "blog": ""},
    "observe.ai":                {"type": "startup",  "blog": ""},
    "hasura":                    {"type": "startup",  "blog": "https://hasura.io/blog"},
    "aryaxai":                   {"type": "startup",  "blog": ""},
    "arya.ai":                   {"type": "startup",  "blog": ""},
}

# Company name normalization — merge variants into canonical name
COMPANY_ALIASES = {
    "tata consultancy services": "TCS",
    "tata consultancy":          "TCS",
    "benovymed healthcare private limited": "Benovymed Healthcare",
    "benovymed healthcare pvt ltd":         "Benovymed Healthcare",
    "benovymed healthcare private ltd":     "Benovymed Healthcare",
    "jpmorgan chase":            "JPMorgan Chase",
    "jp morgan chase":           "JPMorgan Chase",
    "hcl technologies":          "HCLTech",
    "hcltech":                   "HCLTech",
    "lti mindtree":              "LTIMindtree",
    "ltimindtree":               "LTIMindtree",
    "ernst & young":             "EY",
    "ernst and young":           "EY",
}

def normalize_company(name: str) -> str:
    """Canonicalize company name variants."""
    lower = name.lower().strip()
    for alias, canonical in COMPANY_ALIASES.items():
        if alias in lower:
            return canonical
    return name.strip()

def get_company_type(company_name: str) -> str:
    name_lower = company_name.lower().strip()
    # Sort by key length descending so longer (more specific) keys match first
    for key in sorted(COMPANY_META, key=len, reverse=True):
        if key in name_lower:
            return COMPANY_META[key]["type"]
    return "other"

def get_company_blog(company_name: str) -> str:
    name_lower = company_name.lower().strip()
    for key in sorted(COMPANY_META, key=len, reverse=True):
        if key in name_lower:
            return COMPANY_META[key].get("blog", "")
    return ""

def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower().strip()).strip("-")


# ── Load Reddit interview signals ─────────────────────────────────────────────
def load_reddit_signals() -> dict[str, list[str]]:
    """Returns dict of company_name_lower -> [relevant reddit snippets]"""
    signals = defaultdict(list)
    for f in REDDIT_DIR.glob("*.md"):
        try:
            text = f.read_text(encoding="utf-8")
        except Exception:
            continue
        # Split by post/comment blocks
        blocks = re.split(r"\n## ", text)
        for block in blocks:
            block_lower = block.lower()
            for key in COMPANY_META:
                if key in block_lower and len(block) > 100:
                    # Extract first 400 chars of body (after the header lines)
                    lines = block.strip().split("\n")
                    body_lines = [l for l in lines[3:] if l.strip()
                                  and not l.startswith("**") and not l.startswith("---")]
                    snippet = " ".join(body_lines)[:400].strip()
                    if snippet:
                        signals[key].append(snippet)
    return signals


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    # Load parquet
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            df = pd.read_parquet(p)
            break
    else:
        print("[ERROR] No processed parquet found.")
        return

    df = df[~df["is_duplicate"] & (df["source"] != "sample")].copy()
    df["skills_list"] = df["skills_extracted"].apply(
        lambda x: json.loads(x) if isinstance(x, str) and x.startswith("[") else []
    )
    # Normalize company names to merge variants (e.g. "Benovymed Healthcare Pvt Ltd" → "Benovymed Healthcare")
    df["company"] = df["company"].fillna("").apply(normalize_company)
    print(f"[GenJD] Loaded {len(df)} real jobs")

    # Load Reddit signals
    reddit_signals = load_reddit_signals()
    print(f"[GenJD] Reddit signals for {len(reddit_signals)} companies")

    # Group by normalized company name
    company_groups = df.groupby("company")
    print(f"[GenJD] {len(company_groups)} unique companies")

    # Filter: companies with 2+ jobs (enough signal)
    entries = []
    skipped = 0

    for company, group in company_groups:
        if not company or not company.strip():
            skipped += 1
            continue
        if len(group) < 2:
            skipped += 1
            continue

        company_clean = company.strip()
        company_lower = company_clean.lower()

        # Aggregate skills
        all_skills = []
        for sl in group["skills_list"]:
            all_skills.extend(sl)
        skill_counts = Counter(all_skills)
        total_jobs   = len(group)

        # Required: appears in >40% of company's jobs
        required = [s for s, c in skill_counts.most_common(15)
                    if c / total_jobs >= 0.4][:8]
        # Preferred: appears in 15-40%
        preferred = [s for s, c in skill_counts.most_common(20)
                     if 0.15 <= c / total_jobs < 0.4][:6]

        # Role families
        role_counts = group["role_family"].value_counts()
        primary_role = role_counts.index[0] if len(role_counts) > 0 else "other"

        # Seniority
        sen_counts = group["seniority"].value_counts()
        primary_sen = sen_counts.index[0] if len(sen_counts) > 0 else "mid"
        if primary_sen == "unknown":
            primary_sen = "mid"

        # Experience
        exp_vals = group["experience_min_years"].dropna()
        exp_min  = int(exp_vals.min()) if len(exp_vals) > 0 else 0
        exp_max  = int(exp_vals.max()) if len(exp_vals) > 0 else 5
        exp_str  = f"{exp_min}-{exp_max} years" if exp_min != exp_max else f"{exp_min}+ years"

        # Locations
        cities = group["location_city"].value_counts().head(3).index.tolist()
        cities = [c for c in cities if c.strip()]
        location = " / ".join(cities) if cities else "India"

        # Sources
        sources = group["source"].unique().tolist()

        # Company type
        company_type = group["company_type"].mode()[0] if "company_type" in group.columns else get_company_type(company_clean)
        if company_type == "other":
            company_type = get_company_type(company_clean)

        # Reddit signals
        reddit_note = ""
        for key in COMPANY_META:
            if key in company_lower:
                snippets = reddit_signals.get(key, [])
                if snippets:
                    reddit_note = snippets[0][:300]
                break

        # Build entry
        entry = {
            "id":          f"{slugify(company_clean)}-{slugify(primary_role)}-{primary_sen}",
            "company":     company_clean,
            "company_type": company_type,
            "company_blog": get_company_blog(company_clean),
            "title":       primary_role.replace("-", " ").title(),
            "location":    location,
            "seniority":   primary_sen,
            "experience_required": exp_str,
            "jobs_analyzed": total_jobs,
            "data_sources": sources,
            "skills": {
                "required":  required  or ["Python", "SQL"],
                "preferred": preferred or [],
            },
            "role_distribution": {
                k.replace("-", "_"): int(v)
                for k, v in role_counts.items()
            },
            "seniority_distribution": {
                k: int(v) for k, v in sen_counts.items()
            },
        }

        if reddit_note:
            entry["reddit_signal"] = reddit_note

        entries.append(entry)

    # Sort by jobs_analyzed desc
    entries.sort(key=lambda x: -x["jobs_analyzed"])

    print(f"[GenJD] Generated {len(entries)} company entries (skipped {skipped})")

    # Write YAML
    out_yaml = OUT_DIR / "india-companies-generated.yaml"
    with open(out_yaml, "w", encoding="utf-8") as f:
        f.write("# India AI/Data Engineering — Job Descriptions\n")
        f.write("# AUTO-GENERATED from real scraped job data.\n")
        f.write(f"# Source: {len(df)} real jobs from Naukri, Indeed, Glassdoor, Adzuna\n")
        f.write("# DO NOT edit manually — re-run generate_job_descriptions.py\n\n")
        yaml.dump(entries, f, allow_unicode=True, default_flow_style=False,
                  sort_keys=False)

    print(f"[GenJD] Saved → {out_yaml}")

    # Also write a readable markdown summary
    out_md = OUT_DIR / "india-companies-summary.md"
    lines = [
        "# India AI/Data — Company Hiring Profiles",
        "",
        f"Auto-generated from {len(df)} real job postings (Naukri, Indeed, Glassdoor, Adzuna).",
        f"Companies with 2+ job postings: **{len(entries)}**",
        "",
        "| Company | Type | Jobs | Primary Role | Top Skills |",
        "|---------|------|------|-------------|------------|",
    ]
    for e in entries[:40]:
        top_skills = ", ".join(e["skills"]["required"][:4])
        lines.append(
            f"| {e['company']} | {e['company_type']} | {e['jobs_analyzed']} "
            f"| {e['title']} | {top_skills} |"
        )

    lines += [
        "",
        "## Top Skills by Company Type",
        "",
    ]

    # Skills by company type
    for ctype in ["unicorn", "gcc", "startup", "service", "faang"]:
        type_entries = [e for e in entries if e["company_type"] == ctype]
        if not type_entries:
            continue
        all_skills = []
        for e in type_entries:
            all_skills.extend(e["skills"]["required"])
            all_skills.extend(e["skills"]["preferred"])
        top = Counter(all_skills).most_common(8)
        skill_str = ", ".join(f"{s} ({c})" for s, c in top)
        lines.append(f"**{ctype.title()}:** {skill_str}")
        lines.append("")

    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"[GenJD] Summary → {out_md}")

    # Print preview
    print(f"\n── Top 10 Companies by Job Count ──────────────────────")
    for e in entries[:10]:
        print(f"  {e['company']:<30} {e['jobs_analyzed']:>3} jobs  "
              f"{e['company_type']:<10}  {', '.join(e['skills']['required'][:3])}")


if __name__ == "__main__":
    main()
