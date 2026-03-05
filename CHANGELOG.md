# Changelog

All notable changes to this project will be documented here.

---

## [Unreleased]

### Planned
- LLM skill extraction (Step 5.2)
- Analysis notebook (Step 6)
- Report generator (Step 7)
- More company interview data
- Salary analysis page

---

## [0.1.0] — Repo Skeleton

### Added
- Full repo structure with all directories
- `README.md` with scope, taxonomy, milestones
- `docs/data_sources.md` — data sources and ethics notes
- `docs/job_schema.md` — canonical job record schema
- `job-market/src/job_schema.py` — Python dataclass
- `job-market/src/collect/collect_wellfound.py` — Wellfound scraper
- `job-market/src/collect/collect_company_pages.py` — Company pages scraper
- `job-market/src/process/process_jobs.py` — Clean, normalize, deduplicate
- `job-market/src/analyze/skills_baseline.py` — Keyword skill extraction
- `job-market/src/analyze/skills_llm.py` — LLM-based enrichment
- `job-market/app/streamlit_app.py` — Interactive dashboard
- `roles/data-engineer-india.md` — DE role guide with ETL/ELT deep dive
- `roles/data-analyst-india.md` — DA role guide with SQL patterns
- `interviews/sql-python-rounds.md` — SQL + Python interview prep
- `Makefile` — full pipeline runner
- `requirements.txt`
- `.gitignore`
- `CONTRIBUTING.md`
