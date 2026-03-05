"""
skills_baseline.py
Step 5.1: Keyword-based skill extraction from job descriptions.

Fast, deterministic, no API calls needed.
Produces a `skills_extracted` list for each job.

Usage:
    python skills_baseline.py
    python skills_baseline.py --input data/processed/jobs.parquet
"""

import argparse
import json
import re
from pathlib import Path

import pandas as pd
from tqdm import tqdm

# ── Path setup ───────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[4]
PROCESSED_DIR = REPO_ROOT / "data" / "processed"


# ── Skill dictionary ──────────────────────────────────────────────────────────
# Format: "canonical_name": [list of aliases/patterns]
# Add more as you discover them in JDs.

SKILLS = {
    # Languages
    "Python":       [r"\bpython\b"],
    "SQL":          [r"\bsql\b", r"\bpostgresql\b", r"\bmysql\b", r"\bsqlite\b"],
    "Java":         [r"\bjava\b(?!script)"],
    "Scala":        [r"\bscala\b"],
    "Go":           [r"\bgolang\b", r"\b(?<![a-z])go(?![a-z])\b"],
    "R":            [r"\b(?<![a-z])r(?![a-z])\b language", r"\brlang\b"],
    "C++":          [r"\bc\+\+\b", r"\bcpp\b"],

    # ML / AI Frameworks
    "PyTorch":          [r"\bpytorch\b", r"\btorch\b"],
    "TensorFlow":       [r"\btensorflow\b", r"\btf\b(?= \d|\.)"],
    "Keras":            [r"\bkeras\b"],
    "scikit-learn":     [r"\bscikit.learn\b", r"\bsklearn\b"],
    "XGBoost":          [r"\bxgboost\b", r"\bxgb\b"],
    "LightGBM":         [r"\blightgbm\b", r"\blgbm\b"],
    "Hugging Face":     [r"\bhugging.?face\b", r"\btransformers\b(?! architecture)"],
    "JAX":              [r"\bjax\b"],
    "Statsmodels":      [r"\bstatsmodels\b"],

    # LLM / GenAI
    "LangChain":        [r"\blangchain\b"],
    "LlamaIndex":       [r"\bllama.?index\b", r"\bgpt.?index\b"],
    "OpenAI API":       [r"\bopenai\b"],
    "RAG":              [r"\brag\b", r"\bretrieval.?augmented\b"],
    "Fine-tuning LLMs": [r"\bfine.?tun\w+ llm\b", r"\bllm fine.?tun\b", r"\bpeft\b", r"\blora\b", r"\bqlora\b"],
    "Vector DB":        [r"\bvector.?db\b", r"\bpinecone\b", r"\bweaviate\b", r"\bchroma\b", r"\bpgvector\b", r"\bmilvus\b", r"\bqdrant\b"],
    "Prompt Engineering": [r"\bprompt.?engineer\w*\b"],
    "LLM Evaluation":   [r"\bllm eval\w*\b", r"\bragas\b", r"\btrulens\b"],

    # MLOps / Infrastructure
    "Docker":           [r"\bdocker\b"],
    "Kubernetes":       [r"\bkubernetes\b", r"\bk8s\b"],
    "MLflow":           [r"\bmlflow\b"],
    "Kubeflow":         [r"\bkubeflow\b"],
    "Airflow":          [r"\bairflow\b"],
    "Weights & Biases": [r"\bweights.?&.?biases\b", r"\bwandb\b"],
    "DVC":              [r"\bdvc\b"],
    "BentoML":          [r"\bbentoml\b"],
    "Seldon":           [r"\bseldon\b"],
    "Ray":              [r"\bray\b(?= serve|\bray tune\b|\bray train\b)"],
    "Feature Store":    [r"\bfeature.?store\b", r"\bfeast\b", r"\btecton\b"],

    # Data Engineering
    "Apache Spark":     [r"\bspark\b", r"\bpyspark\b"],
    "Kafka":            [r"\bkafka\b"],
    "Flink":            [r"\bflink\b"],
    "dbt":              [r"\bdbt\b"],
    "Airflow":          [r"\bairflow\b"],
    "Hive":             [r"\bhive\b"],
    "Hadoop":           [r"\bhadoop\b"],
    "Databricks":       [r"\bdatabricks\b"],
    "Snowflake":        [r"\bsnowflake\b"],
    "BigQuery":         [r"\bbigquery\b"],
    "Redshift":         [r"\bredshift\b"],
    "dbt":              [r"\bdbt\b(?! core)|\bdbt core\b"],
    "Delta Lake":       [r"\bdelta.?lake\b"],
    "Iceberg":          [r"\biceberg\b"],

    # Data Analysis / BI
    "Pandas":           [r"\bpandas\b"],
    "NumPy":            [r"\bnumpy\b"],
    "Matplotlib":       [r"\bmatplotlib\b"],
    "Seaborn":          [r"\bseaborn\b"],
    "Plotly":           [r"\bplotly\b"],
    "Tableau":          [r"\btableau\b"],
    "Power BI":         [r"\bpower.?bi\b"],
    "Looker":           [r"\blooker\b"],
    "Metabase":         [r"\bmetabase\b"],
    "Superset":         [r"\bsuperset\b"],
    "Excel":            [r"\bexcel\b"],

    # Cloud
    "AWS":              [r"\baws\b", r"\bamazon web services\b"],
    "GCP":              [r"\bgcp\b", r"\bgoogle cloud\b"],
    "Azure":            [r"\bazure\b", r"\bmicrosoft azure\b"],
    "Vertex AI":        [r"\bvertex.?ai\b"],
    "SageMaker":        [r"\bsagemaker\b"],

    # Databases
    "PostgreSQL":       [r"\bpostgresql\b", r"\bpostgres\b"],
    "MySQL":            [r"\bmysql\b"],
    "MongoDB":          [r"\bmongodb\b", r"\bmongo\b"],
    "Redis":            [r"\bredis\b"],
    "Elasticsearch":    [r"\belasticsearch\b", r"\bopensearch\b"],
    "Cassandra":        [r"\bcassandra\b"],

    # Web / API
    "FastAPI":          [r"\bfastapi\b"],
    "Flask":            [r"\bflask\b"],
    "Django":           [r"\bdjango\b"],
    "REST API":         [r"\brest.?api\b", r"\brestful\b"],
    "gRPC":             [r"\bgrpc\b"],

    # Other
    "Git":              [r"\bgit\b(?!hub)"],
    "GitHub":           [r"\bgithub\b"],
    "Terraform":        [r"\bterraform\b"],
    "Linux":            [r"\blinux\b", r"\bunix\b"],
    "Prometheus":       [r"\bprometheus\b"],
    "Grafana":          [r"\bgrafana\b"],
    "CI/CD":            [r"\bci.?cd\b", r"\bgithub actions\b", r"\bjenkins\b"],
    "Streamlit":        [r"\bstreamlit\b"],
}

# Compile patterns once for performance
COMPILED = {
    skill: re.compile("|".join(patterns), re.IGNORECASE)
    for skill, patterns in SKILLS.items()
}


# ── Core extraction ───────────────────────────────────────────────────────────
def extract_skills(text: str) -> list[str]:
    """Extract skills from a text string using keyword matching."""
    found = []
    for skill, pattern in COMPILED.items():
        if pattern.search(text):
            found.append(skill)
    return found


# ── Pipeline ──────────────────────────────────────────────────────────────────
def run(input_path: Path) -> pd.DataFrame:
    print(f"[Skills Baseline] Reading {input_path}")
    df = pd.read_parquet(input_path)

    tqdm.pandas(desc="Extracting skills")
    df["skills_extracted"] = df["description_clean"].progress_apply(
        lambda text: json.dumps(extract_skills(str(text)))
    )

    # Also extract from title (catches brief JDs)
    df["skills_extracted"] = df.apply(
        lambda row: json.dumps(list(set(
            json.loads(row["skills_extracted"]) +
            extract_skills(str(row.get("title", "")))
        ))),
        axis=1
    )

    out_path = input_path.parent / "jobs_with_skills.parquet"
    df.to_parquet(out_path, index=False)
    df.to_csv(out_path.with_suffix(".csv"), index=False)
    print(f"[Skills Baseline] Saved → {out_path}")

    # Quick summary
    all_skills = []
    for s in df[~df["is_duplicate"]]["skills_extracted"]:
        all_skills.extend(json.loads(s))

    from collections import Counter
    top = Counter(all_skills).most_common(20)
    print("\n── Top 20 Skills ───────────────────────────────")
    for skill, count in top:
        bar = "█" * (count * 30 // (top[0][1] + 1))
        print(f"  {skill:<22} {bar} {count}")

    return df


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(PROCESSED_DIR / "jobs.parquet"))
    args = parser.parse_args()
    run(Path(args.input))


if __name__ == "__main__":
    main()
