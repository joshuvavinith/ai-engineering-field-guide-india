"""
streamlit_app.py - Dashboard for India AI/Data job market.
Usage: streamlit run job-market/app/streamlit_app.py
"""
import json
from pathlib import Path
from collections import Counter
import pandas as pd
import plotly.express as px
import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = REPO_ROOT / "data" / "processed" / "jobs_with_skills.parquet"
FALLBACK   = REPO_ROOT / "data" / "processed" / "jobs.parquet"

st.set_page_config(page_title="India AI/Data Job Market", page_icon="IN", layout="wide")

@st.cache_data
def load_data():
    path = DATA_PATH if DATA_PATH.exists() else (FALLBACK if FALLBACK.exists() else None)
    if not path:
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df = df[~df["is_duplicate"]].copy()
    df["skills_list"] = df["skills_extracted"].apply(
        lambda x: json.loads(x) if isinstance(x, str) else []
    )
    return df

df = load_data()

st.title("India AI/Data Engineering Job Market")

if df.empty:
    st.error("No data yet. Run the pipeline first:")
    st.code("python job-market/src/collect/collect_wellfound.py --query \"data engineer\" --location India --max 50\npython job-market/src/process/process_jobs.py\npython job-market/src/analyze/skills_baseline.py")
    st.stop()

# Sidebar
st.sidebar.title("Filters")
roles = st.sidebar.multiselect("Role Family", sorted(df["role_family"].unique()), default=list(df["role_family"].unique()))
cities = st.sidebar.multiselect("City", sorted(df["location_city"].dropna().unique()))
seniority = st.sidebar.multiselect("Seniority", ["fresher","junior","mid","senior","staff","unknown"], default=["fresher","junior","mid","senior","staff","unknown"])

filtered = df[df["role_family"].isin(roles) & df["seniority"].isin(seniority)]
if cities:
    filtered = filtered[filtered["location_city"].isin(cities)]

# KPIs
c1,c2,c3,c4 = st.columns(4)
c1.metric("Total Jobs", f"{len(filtered):,}")
c2.metric("Companies", f"{filtered['company'].nunique():,}")
c3.metric("Cities", f"{filtered['location_city'].nunique():,}")
c4.metric("Roles", f"{filtered['role_family'].nunique():,}")
st.divider()

# Charts
col1, col2 = st.columns(2)
with col1:
    all_skills = []
    for s in filtered["skills_list"]: all_skills.extend(s)
    if all_skills:
        top = Counter(all_skills).most_common(20)
        sdf = pd.DataFrame(top, columns=["Skill","Count"])
        fig = px.bar(sdf, x="Count", y="Skill", orientation="h", title="Top 20 Skills", color="Count", color_continuous_scale="blues")
        fig.update_layout(yaxis={"categoryorder":"total ascending"}, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)

with col2:
    counts = filtered["role_family"].value_counts().reset_index()
    counts.columns = ["role","count"]
    fig2 = px.pie(counts, names="role", values="count", title="Jobs by Role", hole=0.4)
    st.plotly_chart(fig2, use_container_width=True)

col3, col4 = st.columns(2)
with col3:
    city_counts = filtered["location_city"].value_counts().reset_index().head(8)
    city_counts.columns = ["city","count"]
    fig3 = px.bar(city_counts[city_counts["city"].str.strip()!=""], x="city", y="count", title="Jobs by City", color="count", color_continuous_scale="purples")
    st.plotly_chart(fig3, use_container_width=True)

with col4:
    sen_counts = filtered["seniority"].value_counts().reset_index()
    sen_counts.columns = ["seniority","count"]
    fig4 = px.bar(sen_counts, x="seniority", y="count", title="Jobs by Seniority", color="count", color_continuous_scale="oranges")
    st.plotly_chart(fig4, use_container_width=True)

st.divider()
st.subheader("Job Listings")
show_cols = [c for c in ["company","title","role_family","seniority","location_city","company_type","date_scraped"] if c in filtered.columns]
st.dataframe(filtered[show_cols].reset_index(drop=True), use_container_width=True)
