"""
streamlit_app.py
Step 9: Interactive dashboard for exploring India AI/Data job market.

Usage:
    streamlit run job-market/app/streamlit_app.py
    OR:
    make dashboard
"""

import json
from pathlib import Path
from collections import Counter

import pandas as pd
import plotly.express as px
import streamlit as st

# ── Config ────────────────────────────────────────────────────────────────────
REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_PATH = REPO_ROOT / "data" / "processed" / "jobs_with_skills.parquet"
FALLBACK   = REPO_ROOT / "data" / "processed" / "jobs.parquet"

st.set_page_config(
    page_title="India AI/Data Job Market",
    page_icon="🇮🇳",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Load data ─────────────────────────────────────────────────────────────────
@st.cache_data
def load_data() -> pd.DataFrame:
    path = DATA_PATH if DATA_PATH.exists() else FALLBACK
    if not path.exists():
        return pd.DataFrame()
    df = pd.read_parquet(path)
    # Filter out duplicates
    df = df[~df["is_duplicate"]].copy()
    # Parse skills JSON
    df["skills_list"] = df["skills_extracted"].apply(
        lambda x: json.loads(x) if isinstance(x, str) else []
    )
    return df


# ── Sidebar filters ───────────────────────────────────────────────────────────
def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.title("🔍 Filters")

    role_options = sorted(df["role_family"].dropna().unique())
    selected_roles = st.sidebar.multiselect(
        "Role Family", role_options, default=role_options
    )

    city_options = sorted(df["location_city"].dropna().unique())
    city_options = [c for c in city_options if c]
    selected_cities = st.sidebar.multiselect(
        "City", city_options, default=city_options[:6] if city_options else []
    )

    seniority_options = ["fresher", "junior", "mid", "senior", "staff", "unknown"]
    selected_seniority = st.sidebar.multiselect(
        "Seniority", seniority_options, default=seniority_options
    )

    company_type_options = sorted(df["company_type"].dropna().unique())
    selected_company_types = st.sidebar.multiselect(
        "Company Type", company_type_options, default=company_type_options
    )

    filtered = df[
        df["role_family"].isin(selected_roles) &
        (df["location_city"].isin(selected_cities) | (selected_cities == [])) &
        df["seniority"].isin(selected_seniority) &
        df["company_type"].isin(selected_company_types)
    ]
    return filtered


# ── Charts ────────────────────────────────────────────────────────────────────
def chart_top_skills(df: pd.DataFrame, n: int = 25) -> None:
    all_skills = []
    for skills in df["skills_list"]:
        all_skills.extend(skills)
    counts = Counter(all_skills).most_common(n)
    if not counts:
        st.info("No skill data found. Run: make skills")
        return
    skill_df = pd.DataFrame(counts, columns=["Skill", "Count"])
    fig = px.bar(
        skill_df, x="Count", y="Skill", orientation="h",
        title=f"Top {n} Skills",
        color="Count", color_continuous_scale="blues",
    )
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)


def chart_skills_by_role(df: pd.DataFrame, top_n: int = 10) -> None:
    role_skill_data = []
    for role in df["role_family"].unique():
        role_df = df[df["role_family"] == role]
        skills = []
        for s in role_df["skills_list"]:
            skills.extend(s)
        for skill, count in Counter(skills).most_common(top_n):
            role_skill_data.append({"role_family": role, "skill": skill, "count": count})
    if not role_skill_data:
        return
    rdf = pd.DataFrame(role_skill_data)
    selected_role = st.selectbox("Select role", sorted(rdf["role_family"].unique()))
    role_subset = rdf[rdf["role_family"] == selected_role]
    fig = px.bar(
        role_subset, x="count", y="skill", orientation="h",
        title=f"Top Skills — {selected_role}",
        color="count", color_continuous_scale="teal",
    )
    fig.update_layout(yaxis={"categoryorder": "total ascending"}, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)


def chart_role_distribution(df: pd.DataFrame) -> None:
    counts = df["role_family"].value_counts().reset_index()
    counts.columns = ["role_family", "count"]
    fig = px.pie(counts, names="role_family", values="count",
                 title="Jobs by Role Family", hole=0.4)
    st.plotly_chart(fig, use_container_width=True)


def chart_city_distribution(df: pd.DataFrame) -> None:
    counts = df["location_city"].value_counts().reset_index()
    counts.columns = ["city", "count"]
    counts = counts[counts["city"].str.strip() != ""]
    fig = px.bar(
        counts.head(10), x="city", y="count",
        title="Jobs by City", color="count", color_continuous_scale="purples"
    )
    st.plotly_chart(fig, use_container_width=True)


def chart_seniority(df: pd.DataFrame) -> None:
    order = ["fresher", "junior", "mid", "senior", "staff", "unknown"]
    counts = df["seniority"].value_counts().reindex(order, fill_value=0).reset_index()
    counts.columns = ["seniority", "count"]
    fig = px.bar(counts, x="seniority", y="count",
                 title="Jobs by Seniority", color="count", color_continuous_scale="oranges")
    st.plotly_chart(fig, use_container_width=True)


def chart_company_type(df: pd.DataFrame) -> None:
    counts = df["company_type"].value_counts().reset_index()
    counts.columns = ["company_type", "count"]
    fig = px.bar(counts, x="company_type", y="count",
                 title="Jobs by Company Type", color="count", color_continuous_scale="greens")
    st.plotly_chart(fig, use_container_width=True)


# ── Main app ──────────────────────────────────────────────────────────────────
def main():
    # Header
    st.title("🇮🇳 India AI/Data Engineering Job Market")
    st.caption("Data-driven insights from scraped job postings. Run `make collect` to refresh data.")

    df = load_data()

    if df.empty:
        st.error("No data found. Run the pipeline first:")
        st.code("make collect\nmake process\nmake skills")
        st.stop()

    # Filters
    filtered = sidebar_filters(df)

    # KPI row
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Jobs", f"{len(filtered):,}")
    col2.metric("Companies", f"{filtered['company'].nunique():,}")
    col3.metric("Cities", f"{filtered['location_city'].nunique():,}")
    col4.metric("Role Families", f"{filtered['role_family'].nunique():,}")

    st.divider()

    # Row 1: Skills
    st.subheader("📊 Skills Analysis")
    c1, c2 = st.columns(2)
    with c1:
        chart_top_skills(filtered, n=20)
    with c2:
        chart_skills_by_role(filtered)

    st.divider()

    # Row 2: Distribution
    st.subheader("📍 Market Distribution")
    c1, c2 = st.columns(2)
    with c1:
        chart_role_distribution(filtered)
    with c2:
        chart_city_distribution(filtered)

    c3, c4 = st.columns(2)
    with c3:
        chart_seniority(filtered)
    with c4:
        chart_company_type(filtered)

    st.divider()

    # Raw data table
    st.subheader("📋 Job Listings")
    display_cols = ["company", "title", "role_family", "seniority", "location_city",
                    "company_type", "date_scraped", "source_url"]
    available = [c for c in display_cols if c in filtered.columns]
    st.dataframe(
        filtered[available].reset_index(drop=True),
        use_container_width=True,
        column_config={
            "source_url": st.column_config.LinkColumn("Link"),
        }
    )

    st.caption(f"Showing {len(filtered)} of {len(df)} jobs. Last scraped: {df['date_scraped'].max()}")


if __name__ == "__main__":
    main()
