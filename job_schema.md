# Job Schema

Canonical schema for all job records in this dataset.

---

## job_schema.json

```json
{
  "job_id": "string — unique hash (source + url + date)",
  "source": "string — wellfound | company_page | naukri | manual",
  "source_url": "string — original URL of the job posting",
  "date_scraped": "string — ISO 8601 date, e.g. 2025-10-01",
  "date_posted": "string — ISO 8601 date if available, else null",

  "company": "string — company name (normalized)",
  "company_type": "string — startup | unicorn | faang | gcc | service | other",
  "title": "string — job title (raw)",
  "title_normalized": "string — normalized title (lowercase, fluff removed)",
  "role_family": "string — ml-engineer | genai-engineer | mlops-engineer | data-scientist | data-engineer | data-analyst | other",
  "seniority": "string — fresher | junior | mid | senior | staff | unknown",

  "location": "string — raw location string",
  "location_city": "string — normalized city, e.g. Bengaluru",
  "location_state": "string — normalized state, e.g. Karnataka",
  "location_type": "string — onsite | hybrid | remote",
  "metro": "boolean — true if Bengaluru/Hyderabad/Pune/Delhi/Mumbai/Chennai",

  "employment_type": "string — full-time | contract | internship",
  "experience_raw": "string — raw experience string, e.g. '3-5 years'",
  "experience_min_years": "integer or null",
  "experience_max_years": "integer or null",

  "salary_raw": "string or null — raw salary string if available",
  "salary_min_lpa": "float or null — normalized to LPA",
  "salary_max_lpa": "float or null",

  "description_raw": "string — full job description, unmodified",
  "description_clean": "string — description with HTML stripped, whitespace normalized",

  "skills_raw": "list[string] — skills tags from source if available",
  "skills_extracted": "list[string] — skills extracted by our pipeline",

  "responsibilities": "list[string] or null — bullet list extracted by LLM",
  "requirements": "list[string] or null — requirements extracted by LLM",

  "is_duplicate": "boolean — flagged by dedup pipeline",
  "duplicate_of": "string or null — job_id of canonical record"
}
```

---

## Field Notes

### `role_family`
Assigned by our classification pipeline (`job-market/src/analyze/classify_roles.py`). Rules:
- Title contains "genai", "llm", "generative" → `genai-engineer`
- Title contains "mlops", "platform", "infrastructure" + ML context → `mlops-engineer`
- Title contains "data engineer", "etl", "pipeline" → `data-engineer`
- Title contains "data analyst", "business analyst" + technical → `data-analyst`
- Title contains "data scientist", "applied scientist" → `data-scientist`
- Title contains "ml engineer", "machine learning", "ai engineer" → `ml-engineer`

### `seniority`
Heuristic + LLM:
- "fresher", "0-1", "graduate" → `fresher`
- "junior", "1-3" → `junior`
- "3-6", no seniority tag → `mid`
- "senior", "6-9" → `senior`
- "staff", "principal", "lead" → `staff`

### `company_type`
Manually maintained lookup table in `job-market/src/process/company_lookup.py`.

### Location normalization
- "Bangalore", "Bengaluru", "BLR" → `Bengaluru`
- "Delhi", "New Delhi", "NCR", "Gurgaon", "Gurugram", "Noida" → `Delhi NCR`
- "Bombay", "Mumbai", "BOM" → `Mumbai`

---

## Sample Record

```json
{
  "job_id": "a3f8c2b1",
  "source": "wellfound",
  "source_url": "https://wellfound.com/jobs/12345",
  "date_scraped": "2025-10-01",
  "date_posted": "2025-09-28",
  "company": "Swiggy",
  "company_type": "unicorn",
  "title": "Senior Machine Learning Engineer - Recommendations",
  "title_normalized": "senior machine learning engineer recommendations",
  "role_family": "ml-engineer",
  "seniority": "senior",
  "location": "Bengaluru, Karnataka, India",
  "location_city": "Bengaluru",
  "location_state": "Karnataka",
  "location_type": "hybrid",
  "metro": true,
  "employment_type": "full-time",
  "experience_raw": "5-8 years",
  "experience_min_years": 5,
  "experience_max_years": 8,
  "salary_raw": null,
  "salary_min_lpa": null,
  "salary_max_lpa": null,
  "description_raw": "...",
  "description_clean": "...",
  "skills_raw": ["Python", "PyTorch", "Spark", "Kafka"],
  "skills_extracted": ["Python", "PyTorch", "Spark", "Kafka", "MLflow", "Docker"],
  "responsibilities": [
    "Build and scale recommendation models for 100M+ users",
    "Own the full ML lifecycle from feature engineering to production"
  ],
  "requirements": [
    "5+ years experience in ML engineering",
    "Strong Python and distributed systems background"
  ],
  "is_duplicate": false,
  "duplicate_of": null
}
```
