import pandas as pd

df = pd.read_parquet('data/processed/jobs_with_skills.parquet')
df = df[~df['is_duplicate']]
df = df[df['source'] != 'sample']

empty_desc = (df['description_clean'].fillna('').str.strip().str.len() < 50).sum()
has_skills = (df['skills_raw'].fillna('[]') != '[]').sum()

print(f'Total real jobs:              {len(df)}')
print(f'Jobs with empty description:  {empty_desc}/{len(df)}')
print(f'Jobs with skills_raw data:    {has_skills}/{len(df)}')
print()
print('Sources with empty descriptions:')
empty = df[df['description_clean'].fillna('').str.strip().str.len() < 50]
print(empty['source'].value_counts().to_string())
print()
print('Sample of empty-desc job URLs:')
print(empty[['source','company','title','source_url']].head(5).to_string())
