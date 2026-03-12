import pandas as pd
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
PROCESSED = REPO_ROOT / "data" / "processed"

for fname in ["jobs_with_skills.parquet", "jobs.parquet"]:
    p = PROCESSED / fname
    if p.exists():
        df = pd.read_parquet(p)
        break

total  = len(df)
done   = (df["llm_skills"].fillna("{}") != "{}").sum()
empty1 = (df["llm_skills"] == "{}").sum()
empty2 = (df["llm_skills"].isna()).sum()
empty3 = (df["llm_skills"] == "").sum()

print(f"Total jobs       : {total}")
print(f"Skills done      : {done}")
print(f'llm_skills=="{{}}" : {empty1}')
print(f"llm_skills==NaN  : {empty2}")
print(f'llm_skills==""   : {empty3}')
print()
print("Sample llm_skills values (top 5):")
print(df["llm_skills"].value_counts().head(5))
print()
print("Dtypes:")
print(df[["llm_skills"]].dtypes)