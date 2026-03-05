# Data Sources

This document lists all job data sources used in this field guide, the collection method for each, and any legal/ethical notes.

---

## Active Sources

### 1. Wellfound (AngelList Talent)

| Field | Detail |
|-------|--------|
| URL | https://wellfound.com/jobs |
| Focus | Startups, AI-first companies, Series A–C |
| India coverage | Good — many Indian startups list here |
| Method | HTTP requests + BeautifulSoup / Playwright |
| Rate limits | Be respectful — 1 req/2s, rotate user agents |
| ToS notes | Scraping for personal/research use is a grey area. Do not redistribute raw data commercially. |
| Collector | `job-market/src/collect/collect_wellfound.py` |

**What we get:** title, company, location, description, skills tags (often pre-labeled), salary range (when listed), remote/hybrid flag.

---

### 2. Company Career Pages (Direct)

| Field | Detail |
|-------|--------|
| Focus | FAANG India, Unicorns, AI Startups |
| India coverage | Excellent — source of truth |
| Method | Per-company scrapers (Playwright for JS-heavy pages) |
| Rate limits | Very low frequency — these are small pages |
| ToS notes | Generally safest — public job listings are widely considered publicly available data |
| Collector | `job-market/src/collect/collect_company_pages.py` |

**Target companies (initial list):**

```
Flipkart:    https://www.flipkartcareers.com/#!/joblist
Swiggy:      https://careers.swiggy.com/#/careers
Razorpay:    https://razorpay.com/jobs/
PhonePe:     https://www.phonepe.com/en/careers.html
CRED:        https://careers.cred.club/
Zepto:       https://www.zepto.team/careers
Krutrim:     https://krutrim.com/careers
Sarvam AI:   https://www.sarvam.ai/careers
Meesho:      https://meesho.io/jobs
Dunzo:       https://www.dunzo.com/careers
```

---

### 3. Naukri.com *(future — handle carefully)*

| Field | Detail |
|-------|--------|
| URL | https://www.naukri.com |
| Focus | High volume — all company types including service cos |
| India coverage | Best volume in India |
| Method | Playwright (JS-rendered) — **anti-scraping is strong here** |
| ToS notes | Naukri explicitly prohibits scraping in ToS. Use only for manual research / small samples. |
| Collector | Not implemented — flagged for manual data entry or official API if available |

**Recommended alternative:** Use Naukri only for manual pattern research (e.g., checking what skills appear in 20 JDs for a given title). Do not build an automated scraper.

---

### 4. LinkedIn *(future — handle very carefully)*

| Field | Detail |
|-------|--------|
| Method | **Do not scrape.** LinkedIn actively blocks and pursues legal action (hiQ vs LinkedIn). |
| Recommended use | Manual research only — note patterns, don't extract at scale. |
| Alternative | Use LinkedIn's official Job Search API if you get access. |

---

### 5. Instahyre *(future)*

| Field | Detail |
|-------|--------|
| URL | https://www.instahyre.com |
| Focus | Curated product company roles in India |
| Method | Playwright — moderate anti-scraping |
| ToS notes | Research/personal use grey area |

---

## Schema

All collected jobs are normalized to a canonical schema. See [`docs/job_schema.md`](./job_schema.md).

---

## Raw Data Storage

- Location: `data/raw/<source>/<YYYY-MM-DD>.jsonl`
- Format: JSONL (one JSON object per line)
- Naming: `wellfound_2025-10-01.jsonl`, `company_pages_2025-10-01.jsonl`
- **Raw data is gitignored** — do not commit scraped data to the repo.
- Processed/anonymized summaries go to `data/processed/` and may be committed.

---

## Collection Frequency

| Source | Recommended cadence |
|--------|-------------------|
| Company pages | Weekly |
| Wellfound | Weekly |
| Naukri (manual) | Monthly sample |

---

## Ethics & Legal Notes

1. **Respect robots.txt** — all collectors check `robots.txt` before crawling.
2. **Rate limiting** — all collectors enforce minimum delays between requests.
3. **No PII** — we do not collect or store recruiter names, emails, or personal contacts.
4. **Raw data is not redistributed** — only aggregated, anonymized insights are published.
5. **Right to erasure** — if a company requests removal of their job data, we comply immediately.
