# ─────────────────────────────────────────────────────────────────────────────
# AI Engineering Field Guide — India
# Makefile: run the full data pipeline with simple commands
# ─────────────────────────────────────────────────────────────────────────────

PYTHON     := python
SRC        := job-market/src
COLLECT    := $(SRC)/collect
PROCESS    := $(SRC)/process
ANALYZE    := $(SRC)/analyze
APP        := job-market/app
REPORTS    := job-market/reports
NOTEBOOKS  := job-market/notebooks

.PHONY: help install collect process skills skills-llm analyze report dashboard test lint clean all

# ── Help ─────────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  AI Engineering Field Guide — India"
	@echo ""
	@echo "  Commands:"
	@echo "    make install      Install Python dependencies"
	@echo "    make collect      Scrape jobs from all sources"
	@echo "    make process      Clean, normalize, deduplicate raw data"
	@echo "    make skills       Run baseline keyword skill extraction"
	@echo "    make skills-llm   Run LLM-based enrichment (needs OPENAI_API_KEY)"
	@echo "    make analyze      Run analysis notebook (generate charts)"
	@echo "    make report       Generate markdown report"
	@echo "    make dashboard    Launch Streamlit dashboard"
	@echo "    make test         Run tests"
	@echo "    make lint         Run linter"
	@echo "    make clean        Remove generated files"
	@echo "    make all          Run full pipeline (collect → report)"
	@echo ""

# ── Install ───────────────────────────────────────────────────────────────────
install:
	pip install -r requirements.txt
	playwright install chromium

# ── Step 3: Collect ───────────────────────────────────────────────────────────
collect:
	@echo "── Collecting: Wellfound ────────────────────────"
	$(PYTHON) $(COLLECT)/collect_wellfound.py --query "machine learning engineer" --location India --max 200
	$(PYTHON) $(COLLECT)/collect_wellfound.py --query "data engineer" --location India --max 150
	$(PYTHON) $(COLLECT)/collect_wellfound.py --query "data scientist" --location India --max 150
	$(PYTHON) $(COLLECT)/collect_wellfound.py --query "LLM engineer" --location India --max 100
	$(PYTHON) $(COLLECT)/collect_wellfound.py --query "MLOps engineer" --location India --max 100
	$(PYTHON) $(COLLECT)/collect_wellfound.py --query "data analyst" --location India --max 150
	@echo "── Collecting: Company Pages ─────────────────────"
	$(PYTHON) $(COLLECT)/collect_company_pages.py --company all
	@echo "── Collection complete ───────────────────────────"

collect-playwright:
	$(PYTHON) $(COLLECT)/collect_company_pages.py --company all --playwright

# ── Step 4: Process ───────────────────────────────────────────────────────────
process:
	@echo "── Processing raw data ──────────────────────────"
	$(PYTHON) $(PROCESS)/process_jobs.py
	@echo "── Processing complete ──────────────────────────"

# ── Step 5.1: Skills (baseline) ───────────────────────────────────────────────
skills:
	@echo "── Extracting skills (baseline) ─────────────────"
	$(PYTHON) $(ANALYZE)/skills_baseline.py
	@echo "── Skills extraction complete ───────────────────"

# ── Step 5.2: Skills (LLM) ────────────────────────────────────────────────────
skills-llm:
	@echo "── Extracting skills (LLM) ──────────────────────"
	@echo "── Requires OPENAI_API_KEY in .env ──────────────"
	$(PYTHON) $(ANALYZE)/skills_llm.py
	@echo "── LLM enrichment complete ──────────────────────"

# ── Step 6: Analyze ───────────────────────────────────────────────────────────
analyze:
	@echo "── Running analysis notebook ────────────────────"
	jupyter nbconvert --to notebook --execute \
		$(NOTEBOOKS)/analysis_india.ipynb \
		--output $(NOTEBOOKS)/analysis_india_executed.ipynb
	@echo "── Analysis complete ────────────────────────────"

# ── Step 7: Report ────────────────────────────────────────────────────────────
report:
	@echo "── Generating report ────────────────────────────"
	$(PYTHON) $(ANALYZE)/generate_report.py
	@echo "── Report saved to $(REPORTS)/ ──────────────────"

# ── Dashboard ────────────────────────────────────────────────────────────────
dashboard:
	@echo "── Launching Streamlit dashboard ────────────────"
	streamlit run $(APP)/streamlit_app.py

# ── Full pipeline ─────────────────────────────────────────────────────────────
all: collect process skills analyze report
	@echo ""
	@echo "  ✅ Full pipeline complete."
	@echo "  Reports: $(REPORTS)/"
	@echo "  Dashboard: make dashboard"

# ── Dev tools ────────────────────────────────────────────────────────────────
test:
	pytest tests/ -v

lint:
	ruff check job-market/src/
	black --check job-market/src/

format:
	black job-market/src/
	ruff check --fix job-market/src/

# ── Clean ────────────────────────────────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	find . -name ".DS_Store" -delete 2>/dev/null || true

clean-processed:
	rm -f data/processed/*.parquet data/processed/*.csv
	@echo "Processed data cleared. Run: make process"

clean-cache:
	rm -rf data/processed/llm_cache/
	@echo "LLM cache cleared."
