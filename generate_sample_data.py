"""
generate_sample_data.py
Generates realistic sample job data to test the full pipeline
without needing to scrape any websites.

Usage:
    python generate_sample_data.py
"""

import json
import random
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[0]
RAW_DIR = REPO_ROOT / "data" / "raw" / "sample"
RAW_DIR.mkdir(parents=True, exist_ok=True)

JOBS = [
    # Data Engineers
    {"company": "Swiggy", "title": "Senior Data Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "5-8 years", "skills": ["Python", "Spark", "Kafka", "Airflow", "BigQuery", "Docker"]},
    {"company": "Razorpay", "title": "Data Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "3-5 years", "skills": ["Python", "SQL", "Airflow", "dbt", "Redshift"]},
    {"company": "Flipkart", "title": "Senior Data Engineer - Platform", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "5-8 years", "skills": ["Spark", "Kafka", "Flink", "Python", "Kubernetes"]},
    {"company": "PhonePe", "title": "Data Engineer II", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "3-5 years", "skills": ["Python", "Spark", "Kafka", "SQL", "AWS"]},
    {"company": "CRED", "title": "Data Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "2-4 years", "skills": ["Python", "dbt", "Airflow", "BigQuery", "SQL"]},
    {"company": "Zepto", "title": "Data Engineer - Analytics", "location": "Mumbai, Maharashtra, India", "role": "data-engineer", "exp": "2-4 years", "skills": ["Python", "SQL", "Airflow", "Snowflake"]},
    {"company": "Meesho", "title": "Senior Data Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "4-7 years", "skills": ["Spark", "Python", "Kafka", "Hive", "GCP"]},
    {"company": "Dunzo", "title": "Data Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "2-4 years", "skills": ["Python", "Airflow", "SQL", "BigQuery"]},
    {"company": "Groww", "title": "Data Engineer - Fintech", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "3-5 years", "skills": ["Python", "Spark", "Kafka", "SQL", "AWS", "Redshift"]},
    {"company": "Zerodha", "title": "Data Platform Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "3-6 years", "skills": ["Python", "PostgreSQL", "Kafka", "Docker", "Kubernetes"]},
    {"company": "TCS", "title": "ETL Developer", "location": "Hyderabad, Telangana, India", "role": "data-engineer", "exp": "2-5 years", "skills": ["SQL", "Informatica", "Python", "Oracle"]},
    {"company": "Infosys", "title": "Data Engineer - Azure", "location": "Pune, Maharashtra, India", "role": "data-engineer", "exp": "3-6 years", "skills": ["Azure", "SQL", "Python", "Databricks"]},
    {"company": "Walmart Labs", "title": "Senior Data Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-engineer", "exp": "5-8 years", "skills": ["Spark", "Kafka", "Python", "GCP", "BigQuery", "Airflow"]},
    {"company": "Google", "title": "Data Engineer, Ads", "location": "Hyderabad, Telangana, India", "role": "data-engineer", "exp": "4-7 years", "skills": ["Python", "BigQuery", "Dataflow", "Spark", "SQL", "GCP"]},
    {"company": "Microsoft", "title": "Data Engineer - Azure Synapse", "location": "Hyderabad, Telangana, India", "role": "data-engineer", "exp": "3-6 years", "skills": ["Azure", "SQL", "Python", "Spark", "Databricks"]},

    # ML Engineers
    {"company": "Swiggy", "title": "Senior ML Engineer - Recommendations", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "5-8 years", "skills": ["Python", "PyTorch", "Spark", "MLflow", "Docker", "Kubernetes"]},
    {"company": "Flipkart", "title": "ML Engineer - Search", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "3-5 years", "skills": ["Python", "TensorFlow", "scikit-learn", "SQL", "Spark"]},
    {"company": "Razorpay", "title": "ML Engineer - Fraud", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "3-5 years", "skills": ["Python", "XGBoost", "scikit-learn", "SQL", "FastAPI"]},
    {"company": "PhonePe", "title": "Senior ML Engineer", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "5-8 years", "skills": ["Python", "PyTorch", "Kubernetes", "MLflow", "Kafka"]},
    {"company": "Google", "title": "Machine Learning Engineer", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "4-8 years", "skills": ["Python", "TensorFlow", "GCP", "Vertex AI", "Kubernetes"]},
    {"company": "Amazon", "title": "ML Engineer - Alexa", "location": "Hyderabad, Telangana, India", "role": "ml-engineer", "exp": "3-6 years", "skills": ["Python", "PyTorch", "AWS", "SageMaker", "Docker"]},
    {"company": "Krutrim", "title": "ML Research Engineer", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "3-6 years", "skills": ["Python", "PyTorch", "Hugging Face", "CUDA", "Distributed Training"]},
    {"company": "Sarvam AI", "title": "ML Engineer - NLP", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "2-5 years", "skills": ["Python", "PyTorch", "Hugging Face", "NLP", "FastAPI"]},
    {"company": "CRED", "title": "ML Engineer - Credit", "location": "Bengaluru, Karnataka, India", "role": "ml-engineer", "exp": "3-5 years", "skills": ["Python", "XGBoost", "LightGBM", "SQL", "scikit-learn"]},

    # GenAI / LLM Engineers
    {"company": "Krutrim", "title": "LLM Engineer", "location": "Bengaluru, Karnataka, India", "role": "genai-engineer", "exp": "2-5 years", "skills": ["Python", "PyTorch", "Hugging Face", "LangChain", "RAG", "Fine-tuning LLMs"]},
    {"company": "Sarvam AI", "title": "GenAI Engineer", "location": "Bengaluru, Karnataka, India", "role": "genai-engineer", "exp": "2-4 years", "skills": ["Python", "LangChain", "RAG", "OpenAI API", "Vector DB", "FastAPI"]},
    {"company": "Swiggy", "title": "LLM Engineer - AI Products", "location": "Bengaluru, Karnataka, India", "role": "genai-engineer", "exp": "2-4 years", "skills": ["Python", "LangChain", "LlamaIndex", "RAG", "OpenAI API", "FastAPI"]},
    {"company": "Razorpay", "title": "GenAI Engineer - Fintech", "location": "Bengaluru, Karnataka, India", "role": "genai-engineer", "exp": "2-5 years", "skills": ["Python", "LangChain", "RAG", "Vector DB", "OpenAI API"]},
    {"company": "Microsoft", "title": "AI Engineer - Copilot", "location": "Hyderabad, Telangana, India", "role": "genai-engineer", "exp": "3-6 years", "skills": ["Python", "Azure", "LangChain", "OpenAI API", "RAG", "Fine-tuning LLMs"]},
    {"company": "Flipkart", "title": "GenAI Engineer - Search", "location": "Bengaluru, Karnataka, India", "role": "genai-engineer", "exp": "2-5 years", "skills": ["Python", "LangChain", "RAG", "Vector DB", "Hugging Face"]},

    # Data Scientists
    {"company": "Swiggy", "title": "Data Scientist - Growth", "location": "Bengaluru, Karnataka, India", "role": "data-scientist", "exp": "3-5 years", "skills": ["Python", "SQL", "scikit-learn", "XGBoost", "Tableau", "A/B testing"]},
    {"company": "Zomato", "title": "Senior Data Scientist", "location": "Delhi NCR, India", "role": "data-scientist", "exp": "4-7 years", "skills": ["Python", "SQL", "PyTorch", "Spark", "Experimentation"]},
    {"company": "CRED", "title": "Data Scientist - Risk", "location": "Bengaluru, Karnataka, India", "role": "data-scientist", "exp": "3-5 years", "skills": ["Python", "SQL", "XGBoost", "LightGBM", "scikit-learn"]},
    {"company": "Flipkart", "title": "Applied Scientist", "location": "Bengaluru, Karnataka, India", "role": "data-scientist", "exp": "4-7 years", "skills": ["Python", "PyTorch", "SQL", "Spark", "Statistics"]},
    {"company": "Amazon", "title": "Data Scientist - Supply Chain", "location": "Hyderabad, Telangana, India", "role": "data-scientist", "exp": "3-6 years", "skills": ["Python", "SQL", "R", "Statistics", "AWS", "SageMaker"]},

    # Data Analysts
    {"company": "Razorpay", "title": "Data Analyst - Product", "location": "Bengaluru, Karnataka, India", "role": "data-analyst", "exp": "1-3 years", "skills": ["SQL", "Python", "Tableau", "Excel", "A/B testing"]},
    {"company": "Zepto", "title": "Business Analyst", "location": "Mumbai, Maharashtra, India", "role": "data-analyst", "exp": "1-3 years", "skills": ["SQL", "Excel", "Power BI", "Python"]},
    {"company": "PhonePe", "title": "Senior Data Analyst", "location": "Bengaluru, Karnataka, India", "role": "data-analyst", "exp": "3-5 years", "skills": ["SQL", "Python", "Tableau", "Looker", "Statistics"]},
    {"company": "Groww", "title": "Analytics Engineer", "location": "Bengaluru, Karnataka, India", "role": "data-analyst", "exp": "2-4 years", "skills": ["SQL", "dbt", "Looker", "Python", "BigQuery"]},
    {"company": "Meesho", "title": "Data Analyst - Marketing", "location": "Bengaluru, Karnataka, India", "role": "data-analyst", "exp": "1-3 years", "skills": ["SQL", "Python", "Tableau", "Excel"]},

    # MLOps
    {"company": "Flipkart", "title": "MLOps Engineer", "location": "Bengaluru, Karnataka, India", "role": "mlops-engineer", "exp": "3-6 years", "skills": ["Python", "Kubernetes", "Docker", "MLflow", "Kubeflow", "Airflow"]},
    {"company": "Google", "title": "ML Platform Engineer", "location": "Bengaluru, Karnataka, India", "role": "mlops-engineer", "exp": "4-7 years", "skills": ["Python", "Kubernetes", "Vertex AI", "Terraform", "GCP", "MLflow"]},
    {"company": "Swiggy", "title": "MLOps Engineer - Platform", "location": "Bengaluru, Karnataka, India", "role": "mlops-engineer", "exp": "3-5 years", "skills": ["Python", "Kubernetes", "Docker", "Airflow", "MLflow", "Prometheus"]},
    {"company": "Amazon", "title": "ML Engineer - MLOps", "location": "Hyderabad, Telangana, India", "role": "mlops-engineer", "exp": "3-6 years", "skills": ["Python", "AWS", "SageMaker", "Docker", "Kubernetes", "CI/CD"]},
]

DESCRIPTIONS = {
    "data-engineer": "We are looking for a Data Engineer to build and maintain data pipelines at scale. You will work with Python, SQL, and cloud platforms to process millions of events daily. Experience with Apache Spark, Kafka, and Airflow is essential. You will collaborate with ML engineers to build feature pipelines and with analysts to build reliable data models using dbt.",
    "ml-engineer": "We are hiring a Machine Learning Engineer to build and deploy ML models in production. You will own the full ML lifecycle from feature engineering to model serving. Strong Python and PyTorch or TensorFlow skills required. Experience with MLflow, Docker, and Kubernetes is a plus. You will work on real-time inference systems handling millions of requests per day.",
    "genai-engineer": "We are looking for a GenAI Engineer to build LLM-powered features in production. You will design and implement RAG pipelines, fine-tune LLMs, and build AI applications using LangChain and vector databases. Strong Python skills required. Experience with OpenAI API, Hugging Face, and FastAPI is essential.",
    "data-scientist": "We are hiring a Data Scientist to work on high-impact business problems. You will run A/B experiments, build predictive models, and drive data-informed decisions. Strong SQL and Python skills are required. You will work with XGBoost, LightGBM, and scikit-learn for modelling and Tableau or Looker for visualisation.",
    "data-analyst": "We are looking for a Data Analyst to turn data into actionable insights. You will write complex SQL queries, build dashboards in Tableau or Power BI, and collaborate with product teams. Strong analytical skills and business sense required. Experience with Python and A/B testing is a plus.",
    "mlops-engineer": "We are hiring an MLOps Engineer to build and maintain ML infrastructure. You will manage ML pipelines, model registries, and monitoring systems. Strong Kubernetes and Docker skills required. Experience with MLflow, Kubeflow, and CI/CD pipelines is essential. You will help scale our ML platform to support 50+ models in production.",
}

def generate():
    records = []
    today = date.today()

    for i, job in enumerate(JOBS):
        days_ago = random.randint(1, 30)
        posted = (today - timedelta(days=days_ago)).isoformat()

        description = DESCRIPTIONS.get(job["role"], "")

        record = {
            "source": "sample",
            "source_url": f"https://example.com/jobs/{i+1}",
            "date_scraped": today.isoformat(),
            "date_posted": posted,
            "company": job["company"],
            "title": job["title"],
            "location": job["location"],
            "experience_raw": job["exp"],
            "skills_raw": job["skills"],
            "description_raw": description,
            "salary_raw": None,
            "employment_type": "full-time",
        }
        records.append(record)

    out = RAW_DIR / f"sample_{today.isoformat()}.jsonl"
    with open(out, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"[Sample] Generated {len(records)} sample jobs -> {out}")
    print(f"[Sample] Now run:")
    print(f"  python job-market\\src\\process\\process_jobs.py")
    print(f"  python job-market\\src\\analyze\\skills_baseline.py")
    print(f"  streamlit run job-market\\app\\streamlit_app.py")

if __name__ == "__main__":
    generate()
