"""
job_schema.py - Canonical Python dataclass for a job record.
"""
from dataclasses import dataclass, field, asdict
from typing import Optional
import hashlib, json

@dataclass
class Job:
    source: str
    source_url: str
    date_scraped: str
    date_posted: Optional[str] = None
    company: str = ""
    company_type: str = "unknown"
    title: str = ""
    title_normalized: str = ""
    role_family: str = "other"
    seniority: str = "unknown"
    location: str = ""
    location_city: str = ""
    location_state: str = ""
    location_type: str = "unknown"
    metro: bool = False
    employment_type: str = "full-time"
    experience_raw: Optional[str] = None
    experience_min_years: Optional[int] = None
    experience_max_years: Optional[int] = None
    salary_raw: Optional[str] = None
    salary_min_lpa: Optional[float] = None
    salary_max_lpa: Optional[float] = None
    description_raw: str = ""
    description_clean: str = ""
    skills_raw: list = field(default_factory=list)
    skills_extracted: list = field(default_factory=list)
    responsibilities: Optional[list] = None
    requirements: Optional[list] = None
    is_duplicate: bool = False
    duplicate_of: Optional[str] = None
    job_id: str = ""

    def __post_init__(self):
        if not self.job_id:
            raw = f"{self.source}|{self.source_url}|{self.date_scraped}"
            self.job_id = hashlib.md5(raw.encode()).hexdigest()[:8]

    def to_dict(self): return asdict(self)
    def to_json(self): return json.dumps(self.to_dict(), ensure_ascii=False)

    @classmethod
    def from_dict(cls, d):
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
