# 🇮🇳 AI Engineering Field Guide — India

Data-backed field guide to AI/ML/Data engineering roles, skills, and interviews in India.

Everything here is grounded in real data: actual job descriptions scraped and analyzed, verified salary ranges, real interview experiences from Indian companies, and hiring patterns unique to the Indian market.

> Inspired by [alexeygrigorev/ai-engineering-field-guide](https://github.com/alexeygrigorev/ai-engineering-field-guide) — built from scratch for India.

---

## Scope & Success Criteria

| Parameter | Value |
|-----------|-------|
| Time window | Last 60–90 days of job postings |
| Target size (MVP) | 300–800 jobs → grow to 1,500+ |
| Regions | India (Metro / Non-metro tagged) |
| Update cadence | Monthly reports |

### Role Taxonomy

| Role Family | Example Titles |
|------------|---------------|
| `ml-engineer` | ML Engineer, Machine Learning Engineer, AI Engineer |
| `genai-engineer` | LLM Engineer, GenAI Engineer, Prompt Engineer |
| `mlops-engineer` | MLOps Engineer, ML Platform Engineer, AI Infrastructure |
| `data-scientist` | Data Scientist, Applied Scientist, Research Scientist |
| `data-engineer` | Data Engineer, Analytics Engineer, ETL Engineer |
| `data-analyst` | Data Analyst, Business Analyst (technical), BI Engineer |

---

## Repo Structure

```
ai-engineering-field-guide-india/
├── data/
│   ├── raw/                  # Raw scraped JSON/JSONL (gitignored)
│   └── processed/            # Cleaned + normalized Parquet/CSV
├── job-market/
│   ├── notebooks/            # EDA and analysis notebooks
│   ├── src/
│   │   ├── collect/          # One collector per source
│   │   ├── process/          # Cleaning, deduplication, normalization
│   │   └── analyze/          # Skill extraction, role tagging
│   ├── reports/              # Generated markdown + chart reports
│   └── app/                  # Streamlit dashboard
├── roles/                    # Role pages (data-backed)
├── interviews/               # Interview prep by role
├── projects/                 # Starter project templates
├── docs/                     # Data sources, schema docs
├── images/                   # Charts and screenshots
├── Makefile                  # make collect / process / analyze / report
├── requirements.txt
├── CHANGELOG.md
└── README.md
```

---

## Milestones

### Milestone 1 — MVP
- [ ] Collect 300 jobs (Wellfound + company pages)
- [ ] Baseline skill extraction (keyword matching)
- [ ] Analysis notebook with charts
- [ ] 3 role pages (ML Engineer, GenAI Engineer, Data Engineer)

### Milestone 2 — Upgraded
- [ ] LLM-based skill + seniority extraction
- [ ] Better role taxonomy
- [ ] Streamlit dashboard

### Milestone 3 — Scale
- [ ] 1,500+ jobs
- [ ] Monthly report automation
- [ ] Interview prep packs
- [ ] Project starter templates

---

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Collect jobs
make collect

# 3. Process + clean
make process

# 4. Run analysis
make analyze

# 5. Generate report
make report

# 6. Launch dashboard
make dashboard
```

---

## Content

### 📊 Job Market
- [Data Sources](./docs/data_sources.md)
- [India Job Market Report](./job-market/reports/) *(generated)*

### 🎯 Roles
- [ML Engineer — India](./roles/ml-engineer-india.md)
- [GenAI / LLM Engineer — India](./roles/genai-engineer-india.md)
- [MLOps Engineer — India](./roles/mlops-engineer-india.md)
- [Data Engineer — India](./roles/data-engineer-india.md)
- [Data Scientist — India](./roles/data-scientist-india.md)
- [Data Analyst — India](./roles/data-analyst-india.md)

### 🎤 Interview Prep
- [ML Coding Rounds](./interviews/ml-coding-rounds.md)
- [GenAI Take-Home Assignments](./interviews/genai-take-home.md)
- [SQL + Python Round Patterns](./interviews/sql-python-rounds.md)
- [System Design for AI](./interviews/ai-system-design.md)

### 🗂️ Project Templates
- [RAG on Indian Domain Dataset](./projects/rag-indian-domain/)
- [RAG Evaluation Harness](./projects/rag-eval-harness/)
- [Batch Inference Pipeline](./projects/batch-inference-pipeline/)
- [ML Training Pipeline](./projects/ml-training-pipeline/)

---

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md). Interview experiences and salary data especially welcome.

---

## About

Built to be the go-to India-specific resource for AI/Data engineering careers — data-driven like the original field guide, but India-first.

⭐ Star to follow updates.
