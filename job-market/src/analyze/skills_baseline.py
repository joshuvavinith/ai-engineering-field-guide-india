"""
skills_baseline.py - Keyword-based skill extraction.
Usage: python job-market/src/analyze/skills_baseline.py
"""
import argparse, json, re
from pathlib import Path
from collections import Counter
import pandas as pd
from tqdm import tqdm

# Fix: resolve from this file's location up to repo root
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent.parent  # analyze -> src -> job-market -> root
PROCESSED_DIR = REPO_ROOT / "data" / "processed"

print(f"[Skills] Repo root:     {REPO_ROOT}")
print(f"[Skills] Processed dir: {PROCESSED_DIR}")

SKILLS = {
    "Python": [r"\bpython\b"], "SQL": [r"\bsql\b"],
    "Java": [r"\bjava\b(?!script)"], "Scala": [r"\bscala\b"],
    "Go": [r"\bgolang\b"], "R": [r"\brlang\b"],
    "PyTorch": [r"\bpytorch\b"], "TensorFlow": [r"\btensorflow\b"],
    "scikit-learn": [r"\bscikit.learn\b", r"\bsklearn\b"],
    "XGBoost": [r"\bxgboost\b"], "LightGBM": [r"\blightgbm\b"],
    "Hugging Face": [r"\bhugging.?face\b", r"\btransformers\b"],
    "LangChain": [r"\blangchain\b"], "LlamaIndex": [r"\bllama.?index\b"],
    "OpenAI API": [r"\bopenai\b"], "RAG": [r"\brag\b", r"\bretrieval.?augmented\b"],
    "Vector DB": [r"\bpinecone\b", r"\bweaviate\b", r"\bchroma\b", r"\bpgvector\b"],
    "Fine-tuning LLMs": [r"\bpeft\b", r"\blora\b", r"\bqlora\b", r"\bfine.?tun"],
    "Docker": [r"\bdocker\b"], "Kubernetes": [r"\bkubernetes\b", r"\bk8s\b"],
    "MLflow": [r"\bmlflow\b"], "Kubeflow": [r"\bkubeflow\b"],
    "Airflow": [r"\bairflow\b"], "Weights & Biases": [r"\bwandb\b"],
    "Apache Spark": [r"\bspark\b", r"\bpyspark\b"], "Kafka": [r"\bkafka\b"],
    "Flink": [r"\bflink\b"], "dbt": [r"\bdbt\b"],
    "Databricks": [r"\bdatabricks\b"], "Snowflake": [r"\bsnowflake\b"],
    "BigQuery": [r"\bbigquery\b"], "Redshift": [r"\bredshift\b"],
    "Pandas": [r"\bpandas\b"], "NumPy": [r"\bnumpy\b"],
    "Tableau": [r"\btableau\b"], "Power BI": [r"\bpower.?bi\b"],
    "Looker": [r"\blooker\b"],
    "AWS": [r"\baws\b"], "GCP": [r"\bgcp\b", r"\bgoogle cloud\b"],
    "Azure": [r"\bazure\b"], "Vertex AI": [r"\bvertex.?ai\b"],
    "SageMaker": [r"\bsagemaker\b"],
    "PostgreSQL": [r"\bpostgresql\b", r"\bpostgres\b"],
    "MongoDB": [r"\bmongodb\b"], "Redis": [r"\bredis\b"],
    "FastAPI": [r"\bfastapi\b"], "Flask": [r"\bflask\b"],
    "Terraform": [r"\bterraform\b"], "Prometheus": [r"\bprometheus\b"],
    "Grafana": [r"\bgrafana\b"], "Streamlit": [r"\bstreamlit\b"],
    "CI/CD": [r"\bci.?cd\b", r"\bgithub actions\b", r"\bjenkins\b"],
    "Statistics": [r"\bstatistics\b", r"\bstatistical\b"],
    "A/B testing": [r"\ba.?b test", r"\bexperimentation\b"],
    "Excel": [r"\bexcel\b"],
}
COMPILED = {skill: re.compile("|".join(p), re.IGNORECASE) for skill, p in SKILLS.items()}

def extract_skills(text):
    return [s for s, pat in COMPILED.items() if pat.search(str(text))]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(PROCESSED_DIR / "jobs.parquet"))
    args = parser.parse_args()
    path = Path(args.input)
    if not path.exists():
        print(f"[ERROR] Not found: {path}")
        print("  Run first: python job-market\\src\\process\\process_jobs.py")
        return
    print(f"[Skills] Reading {path}")
    df = pd.read_parquet(path)

    tqdm.pandas(desc="Extracting skills")

    # Extract from description + skills_raw combined
    def get_skills(row):
        text = str(row.get("description_clean", ""))
        raw = row.get("skills_raw", "[]")
        if isinstance(raw, str):
            try: text += " " + " ".join(json.loads(raw))
            except: pass
        return json.dumps(extract_skills(text))

    df["skills_extracted"] = df.progress_apply(get_skills, axis=1)

    out = path.parent / "jobs_with_skills.parquet"
    df.to_parquet(out, index=False)
    df.to_csv(out.with_suffix(".csv"), index=False)
    print(f"[Skills] Saved -> {out}")

    all_skills = []
    for s in df[~df["is_duplicate"]]["skills_extracted"]:
        all_skills.extend(json.loads(s))
    top = Counter(all_skills).most_common(20)
    print("\n-- Top 20 Skills --")
    for skill, count in top:
        bar = "█" * (count * 25 // (top[0][1] + 1))
        print(f"  {skill:<22} {bar} {count}")

if __name__ == "__main__":
    main()
