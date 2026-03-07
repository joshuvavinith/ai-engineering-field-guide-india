"""
debug_skills.py - Check why skill counts are still low after JD fetch
"""
import json, re
from pathlib import Path
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent
PROCESSED = REPO_ROOT / "data" / "processed"

df = pd.read_parquet(PROCESSED / "jobs_with_skills.parquet")
df = df[~df["is_duplicate"] & (df["source"] != "sample")]

print(f"Total jobs: {len(df)}")
print()

# Check description lengths
df["desc_len"] = df["description_clean"].fillna("").str.len()
print("Description length distribution:")
print(f"  Empty (< 50 chars):    {(df['desc_len'] < 50).sum()}")
print(f"  Short (50–200 chars):  {((df['desc_len'] >= 50) & (df['desc_len'] < 200)).sum()}")
print(f"  Good (200–1000 chars): {((df['desc_len'] >= 200) & (df['desc_len'] < 1000)).sum()}")
print(f"  Full (1000+ chars):    {(df['desc_len'] >= 1000).sum()}")
print()

# Check skills_extracted vs description
print("Skills extracted column sample:")
sample = df[df["desc_len"] > 200][["title", "desc_len", "skills_extracted", "description_clean"]].head(3)
for _, row in sample.iterrows():
    print(f"\n  Title: {row['title']}")
    print(f"  Desc length: {row['desc_len']}")
    print(f"  Skills extracted: {row['skills_extracted']}")
    print(f"  Desc snippet: {row['description_clean'][:200]}")

print()

# Manual skill check on descriptions
test_skills = ["python", "sql", "spark", "aws", "docker", "rag", "langchain"]
print("Manual skill scan across ALL text (title + desc + skills_raw):")
all_text = (
    df["title"].fillna("") + " " +
    df["description_clean"].fillna("") + " " +
    df["skills_raw"].fillna("") + " " +
    df["skills_extracted"].fillna("")
).str.lower()

for sk in test_skills:
    c = all_text.str.contains(re.escape(sk), regex=True).sum()
    print(f"  {sk:<15} {c:>4} jobs  ({c/len(df)*100:.1f}%)")

print()
# Check if skills_baseline has been run (skills_extracted populated)
has_extracted = (df["skills_extracted"].fillna("[]") != "[]").sum()
print(f"Jobs with skills_extracted populated: {has_extracted}/{len(df)}")
print()
print("skills_extracted sample values:")
print(df["skills_extracted"].value_counts().head(5))
