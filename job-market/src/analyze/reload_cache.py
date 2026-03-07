"""
reload_cache.py
Reads all cached JDs and writes them back into the parquet file.
Run this when fetch_jd.py ran but descriptions are still empty in parquet.

Usage: python job-market/src/analyze/reload_cache.py
"""

import json, re
from pathlib import Path
import pandas as pd

REPO_ROOT  = Path(__file__).resolve().parent.parent.parent.parent
PROCESSED  = REPO_ROOT / "data" / "processed"
CACHE_DIR  = PROCESSED / "jd_cache"

# ── Skill dictionary (comprehensive) ─────────────────────────────────────────
SKILLS = {
    # Languages
    "Python": r"\bpython\b",
    "SQL": r"\bsql\b",
    "Java": r"\bjava\b",
    "Scala": r"\bscala\b",
    "R": r"\b(?:r programming|r language|\br\b(?= for| studio))",
    "Go": r"\bgolang\b|\bgo\b(?= programming| lang)",
    "TypeScript": r"\btypescript\b",
    "JavaScript": r"\bjavascript\b|\bjs\b",
    "C++": r"\bc\+\+",
    "Bash": r"\bbash\b|\bshell scripting\b",

    # Data Engineering
    "Apache Spark": r"\bspark\b|\bpyspark\b",
    "Apache Kafka": r"\bkafka\b",
    "Apache Airflow": r"\bairflow\b",
    "dbt": r"\bdbt\b",
    "Databricks": r"\bdatabricks\b",
    "Snowflake": r"\bsnowflake\b",
    "BigQuery": r"\bbigquery\b",
    "Redshift": r"\bredshift\b",
    "Hive": r"\bhive\b",
    "Flink": r"\bflink\b",
    "Delta Lake": r"\bdelta lake\b",
    "Apache Iceberg": r"\biceberg\b",
    "Data Pipeline": r"\bdata pipeline\b|\betl\b|\belt\b",
    "Data Warehouse": r"\bdata warehouse\b|\bdwh\b",
    "Data Lake": r"\bdata lake\b",
    "NiFi": r"\bnifi\b|\bapache nifi\b",

    # ML/DL
    "PyTorch": r"\bpytorch\b",
    "TensorFlow": r"\btensorflow\b",
    "Scikit-learn": r"\bscikit.?learn\b|\bsklearn\b",
    "XGBoost": r"\bxgboost\b",
    "LightGBM": r"\blightgbm\b",
    "Deep Learning": r"\bdeep learning\b",
    "Neural Networks": r"\bneural network\b",
    "Computer Vision": r"\bcomputer vision\b|\bcv\b(?= model)",
    "NLP": r"\bnlp\b|\bnatural language processing\b",
    "Fine-tuning": r"\bfine.?tun",
    "Model Training": r"\bmodel training\b|\btrain.*model\b",
    "Feature Engineering": r"\bfeature engineering\b|\bfeature store\b",
    "MLflow": r"\bmlflow\b",
    "Kubeflow": r"\bkubeflow\b",

    # GenAI
    "RAG": r"\brag\b|\bretrieval.?augmented\b",
    "LangChain": r"\blangchain\b",
    "LangGraph": r"\blanggraph\b",
    "LlamaIndex": r"\bllamaindex\b|\bllama.?index\b",
    "LLM": r"\bllm\b|\blarge language model\b",
    "OpenAI": r"\bopenai\b|\bgpt.?[34]\b|\bgpt-4\b",
    "Hugging Face": r"\bhugging.?face\b|\btransformers\b(?= library)",
    "Prompt Engineering": r"\bprompt engineer\b|\bprompt design\b",
    "Vector Database": r"\bvector.?db\b|\bvector database\b|\bvector store\b",
    "Pinecone": r"\bpinecone\b",
    "Weaviate": r"\bweaviate\b",
    "ChromaDB": r"\bchromadb\b|\bchroma\b(?= vector)",
    "Embeddings": r"\bembedding\b",
    "Agents": r"\bai agent\b|\bagentic\b|\bagent workflow\b",
    "CrewAI": r"\bcrewai\b",

    # Cloud
    "AWS": r"\baws\b|\bamazon web services\b",
    "Azure": r"\bazure\b|\bmicrosoft azure\b",
    "GCP": r"\bgcp\b|\bgoogle cloud\b",
    "S3": r"\bamazon s3\b|\bs3 bucket\b",
    "SageMaker": r"\bsagemaker\b",
    "Azure ML": r"\bazure ml\b|\bazure machine learning\b",
    "Vertex AI": r"\bvertex ai\b",

    # DevOps/MLOps
    "Docker": r"\bdocker\b",
    "Kubernetes": r"\bkubernetes\b|\bk8s\b",
    "CI/CD": r"\bci/?cd\b|\bcontinuous integration\b|\bcontinuous deployment\b",
    "Terraform": r"\bterraform\b",
    "Jenkins": r"\bjenkins\b",
    "GitHub Actions": r"\bgithub actions\b",
    "MLOps": r"\bmlops\b|\bml ops\b",

    # Databases
    "PostgreSQL": r"\bpostgresql\b|\bpostgres\b",
    "MySQL": r"\bmysql\b",
    "MongoDB": r"\bmongodb\b",
    "Redis": r"\bredis\b",
    "Elasticsearch": r"\belasticsearch\b",
    "Cassandra": r"\bcassandra\b",
    "DynamoDB": r"\bdynamodb\b",

    # Analytics/BI
    "Tableau": r"\btableau\b",
    "Power BI": r"\bpower.?bi\b",
    "Looker": r"\blooker\b",
    "Excel": r"\bexcel\b|\bms.?excel\b",
    "Pandas": r"\bpandas\b",
    "NumPy": r"\bnumpy\b",
    "Statistics": r"\bstatistics\b|\bstatistical\b",
    "A/B Testing": r"\ba/?b test\b|\bexperimentation\b",

    # Web
    "FastAPI": r"\bfastapi\b",
    "Flask": r"\bflask\b",
    "Django": r"\bdjango\b",
    "React": r"\breact\b|\breact\.?js\b",
    "REST API": r"\brest\s?api\b|\brestful\b",
    "GraphQL": r"\bgraphql\b",
    "Microservices": r"\bmicroservice\b",
}

def extract_skills(text: str) -> list[str]:
    if not text or len(text) < 20:
        return []
    found = []
    text_lower = text.lower()
    for skill, pattern in SKILLS.items():
        if re.search(pattern, text_lower):
            found.append(skill)
    return found


def main():
    # Load parquet
    for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
        p = PROCESSED / fname
        if p.exists():
            break
    else:
        print("[ERROR] No processed data found.")
        return

    print(f"[ReloadCache] Reading {p.name}")
    df = pd.read_parquet(p)
    print(f"[ReloadCache] {len(df)} total rows")

    # Check cache
    cache_files = list(CACHE_DIR.glob("*.json"))
    print(f"[ReloadCache] Found {len(cache_files)} cached JDs")

    # Build job_id -> cache map
    cache_map = {}
    for cf in cache_files:
        try:
            with open(cf, encoding="utf-8") as f:
                data = json.load(f)
            cache_map[cf.stem] = data
        except Exception:
            continue

    print(f"[ReloadCache] Loaded {len(cache_map)} valid cache entries")

    # Apply cache to dataframe
    desc_filled = 0
    skills_filled = 0

    for idx, row in df.iterrows():
        job_id = row.get("job_id", "")
        if job_id not in cache_map:
            continue

        cached = cache_map[job_id]
        current_desc = str(row.get("description_clean", "") or "")

        # Fill description if empty
        if len(current_desc.strip()) < 50 and cached.get("description_clean"):
            df.at[idx, "description_clean"] = cached["description_clean"]
            df.at[idx, "description_raw"]   = cached.get("description_raw", cached["description_clean"])
            desc_filled += 1

        # Fill experience if empty
        if not row.get("experience_raw") and cached.get("experience_raw"):
            df.at[idx, "experience_raw"] = cached["experience_raw"]

        # Fill salary if empty
        if not row.get("salary_raw") and cached.get("salary_raw"):
            df.at[idx, "salary_raw"] = cached["salary_raw"]

        # Fill skills_raw if empty
        existing = str(row.get("skills_raw", "[]") or "[]")
        try:
            existing_list = json.loads(existing)
        except Exception:
            existing_list = []

        if not existing_list and cached.get("skills_raw"):
            try:
                new_skills = json.loads(cached["skills_raw"]) if isinstance(cached["skills_raw"], str) else cached["skills_raw"]
                if new_skills:
                    df.at[idx, "skills_raw"] = json.dumps(new_skills)
                    skills_filled += 1
            except Exception:
                pass

    print(f"[ReloadCache] Descriptions filled: {desc_filled}")
    print(f"[ReloadCache] Skills_raw filled:   {skills_filled}")

    # Re-run skill extraction on ALL rows with good descriptions
    print(f"\n[ReloadCache] Re-extracting skills from descriptions...")
    extracted_count = 0

    for idx, row in df.iterrows():
        desc = str(row.get("description_clean", "") or "")
        raw  = str(row.get("skills_raw", "") or "")
        full_text = desc + " " + raw

        if len(full_text.strip()) < 20:
            continue

        skills = extract_skills(full_text)

        # Merge with existing extracted skills
        existing_extracted = []
        try:
            existing_extracted = json.loads(str(row.get("skills_extracted", "[]") or "[]"))
        except Exception:
            pass

        merged = list(dict.fromkeys(existing_extracted + skills))  # dedup preserving order
        df.at[idx, "skills_extracted"] = json.dumps(merged)
        if merged:
            extracted_count += 1

    print(f"[ReloadCache] Jobs with skills extracted: {extracted_count}/{len(df)}")

    # Save
    df.to_parquet(p, index=False)
    df.to_csv(p.with_suffix(".csv"), index=False)
    print(f"[ReloadCache] Saved -> {p}")

    # Quick summary
    real = df[~df["is_duplicate"] & (df["source"] != "sample")]
    print(f"\n── Verification ───────────────────────────────")
    print(f"Real jobs:                {len(real)}")
    desc_filled_check = (real["description_clean"].fillna("").str.len() > 50).sum()
    print(f"Jobs with descriptions:   {desc_filled_check}/{len(real)}")
    has_skills = (real["skills_extracted"].fillna("[]") != "[]").sum()
    print(f"Jobs with skills:         {has_skills}/{len(real)}")

    # Top skills check
    print(f"\nTop skill counts (sanity check):")
    all_text = (real["description_clean"].fillna("") + " " + real["skills_extracted"].fillna("")).str.lower()
    for sk in ["python", "sql", "spark", "aws", "docker", "rag", "langchain", "pytorch"]:
        c = all_text.str.contains(re.escape(sk), regex=True).sum()
        print(f"  {sk:<15} {c:>4} ({c/len(real)*100:.1f}%)")

    print(f"\nNext: python job-market\\src\\analyze\\enrich_jobs.py")
    print(f"Then: python job-market\\src\\analyze\\generate_report.py")


if __name__ == "__main__":
    main()
