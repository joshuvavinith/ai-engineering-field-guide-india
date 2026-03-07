"""
streamlit_app.py - Enhanced dashboard with salary analysis.
Usage: streamlit run job-market/app/streamlit_app.py
"""

import json
from pathlib import Path
from collections import Counter

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent.parent
DATA_PATH  = REPO_ROOT / "data" / "processed" / "jobs_with_skills.parquet"
FALLBACK   = REPO_ROOT / "data" / "processed" / "jobs.parquet"

st.set_page_config(
    page_title="India AI/Data Job Market",
    page_icon="🇮🇳",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .metric-card {
        background: #1e1e2e;
        border-radius: 10px;
        padding: 16px;
        border: 1px solid #313244;
    }
    .salary-highlight {
        font-size: 1.4rem;
        font-weight: bold;
        color: #a6e3a1;
    }
    div[data-testid="metric-container"] {
        background: #1e1e2e;
        border: 1px solid #313244;
        border-radius: 8px;
        padding: 12px;
    }
</style>
""", unsafe_allow_html=True)


# ── Load data ─────────────────────────────────────────────────────────────────
@st.cache_data(ttl=300)
def load_data() -> pd.DataFrame:
    path = DATA_PATH if DATA_PATH.exists() else (FALLBACK if FALLBACK.exists() else None)
    if not path:
        return pd.DataFrame()
    df = pd.read_parquet(path)
    df = df[~df["is_duplicate"]].copy()
    df["skills_list"] = df["skills_extracted"].apply(
        lambda x: json.loads(x) if isinstance(x, str) else []
    )
    # Parse salary columns if present
    for col in ["salary_min_lpa", "salary_max_lpa"]:
        if col not in df.columns:
            df[col] = None
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["salary_mid_lpa"] = (df["salary_min_lpa"] + df["salary_max_lpa"]) / 2
    return df


# ── Sidebar ───────────────────────────────────────────────────────────────────
def sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.title("🔍 Filters")

    roles = sorted(df["role_family"].dropna().unique())
    selected_roles = st.sidebar.multiselect("Role Family", roles, default=roles)

    cities = sorted([c for c in df["location_city"].dropna().unique() if c.strip()])
    selected_cities = st.sidebar.multiselect("City", cities)

    seniority_opts = ["fresher", "junior", "mid", "senior", "staff", "unknown"]
    selected_seniority = st.sidebar.multiselect("Seniority", seniority_opts, default=seniority_opts)

    company_types = sorted(df["company_type"].dropna().unique())
    selected_company_types = st.sidebar.multiselect("Company Type", company_types, default=company_types)

    sources = sorted(df["source"].dropna().unique())
    selected_sources = st.sidebar.multiselect("Data Source", sources, default=list(sources))

    st.sidebar.divider()
    salary_filter = st.sidebar.checkbox("Only jobs with salary data", value=False)

    filtered = df[
        df["role_family"].isin(selected_roles) &
        df["seniority"].isin(selected_seniority) &
        df["company_type"].isin(selected_company_types) &
        df["source"].isin(selected_sources)
    ]
    if selected_cities:
        filtered = filtered[filtered["location_city"].isin(selected_cities)]
    if salary_filter:
        filtered = filtered[filtered["salary_mid_lpa"].notna()]

    return filtered


# ── Chart helpers ─────────────────────────────────────────────────────────────
def chart_top_skills(df, n=20):
    all_skills = []
    for s in df["skills_list"]: all_skills.extend(s)
    if not all_skills:
        st.info("No skill data. Run: python job-market\\src\\analyze\\skills_baseline.py")
        return
    counts = Counter(all_skills).most_common(n)
    sdf = pd.DataFrame(counts, columns=["Skill", "Count"])
    fig = px.bar(sdf, x="Count", y="Skill", orientation="h",
                 title=f"Top {n} Skills", color="Count",
                 color_continuous_scale="blues")
    fig.update_layout(yaxis={"categoryorder": "total ascending"},
                      showlegend=False, height=500)
    st.plotly_chart(fig, use_container_width=True)


def chart_skills_by_role(df):
    role = st.selectbox("Select role for skill breakdown",
                        sorted(df["role_family"].unique()), key="role_select")
    role_df = df[df["role_family"] == role]
    skills = []
    for s in role_df["skills_list"]: skills.extend(s)
    if not skills:
        st.info("No skills found for this role.")
        return
    top = Counter(skills).most_common(15)
    sdf = pd.DataFrame(top, columns=["Skill", "Count"])
    fig = px.bar(sdf, x="Count", y="Skill", orientation="h",
                 title=f"Top Skills — {role}", color="Count",
                 color_continuous_scale="teal")
    fig.update_layout(yaxis={"categoryorder": "total ascending"},
                      showlegend=False, height=450)
    st.plotly_chart(fig, use_container_width=True)


def chart_salary_by_role(df):
    sal_df = df[df["salary_mid_lpa"].notna() & (df["salary_mid_lpa"] > 0)].copy()
    if sal_df.empty:
        st.info("No salary data yet. Add Adzuna API key in .env to get salary data.")
        return
    fig = px.box(sal_df, x="role_family", y="salary_mid_lpa",
                 title="Salary Distribution by Role (LPA)",
                 color="role_family",
                 labels={"salary_mid_lpa": "Salary (LPA)", "role_family": "Role"})
    fig.update_layout(showlegend=False, height=400)
    st.plotly_chart(fig, use_container_width=True)


def chart_salary_by_city(df):
    sal_df = df[df["salary_mid_lpa"].notna() &
                (df["salary_mid_lpa"] > 0) &
                (df["location_city"].str.strip() != "")].copy()
    if sal_df.empty:
        st.info("No salary + city data available yet.")
        return
    city_sal = sal_df.groupby("location_city")["salary_mid_lpa"].median().reset_index()
    city_sal.columns = ["city", "median_salary_lpa"]
    city_sal = city_sal.sort_values("median_salary_lpa", ascending=False).head(8)
    fig = px.bar(city_sal, x="city", y="median_salary_lpa",
                 title="Median Salary by City (LPA)",
                 color="median_salary_lpa",
                 color_continuous_scale="greens",
                 labels={"median_salary_lpa": "Median Salary (LPA)"})
    fig.update_layout(showlegend=False, height=350)
    st.plotly_chart(fig, use_container_width=True)


def chart_salary_by_seniority(df):
    sal_df = df[df["salary_mid_lpa"].notna() & (df["salary_mid_lpa"] > 0)].copy()
    if sal_df.empty:
        st.info("No salary data yet.")
        return
    order = ["fresher", "junior", "mid", "senior", "staff"]
    sal_df = sal_df[sal_df["seniority"].isin(order)]
    fig = px.violin(sal_df, x="seniority", y="salary_mid_lpa",
                    category_orders={"seniority": order},
                    title="Salary Distribution by Seniority (LPA)",
                    color="seniority", box=True,
                    labels={"salary_mid_lpa": "Salary (LPA)"})
    fig.update_layout(showlegend=False, height=400)
    st.plotly_chart(fig, use_container_width=True)


def chart_salary_by_company_type(df):
    sal_df = df[df["salary_mid_lpa"].notna() & (df["salary_mid_lpa"] > 0)].copy()
    if sal_df.empty:
        return
    ct_sal = sal_df.groupby("company_type")["salary_mid_lpa"].agg(["median", "mean", "count"]).reset_index()
    ct_sal.columns = ["company_type", "median_lpa", "mean_lpa", "job_count"]
    ct_sal = ct_sal.sort_values("median_lpa", ascending=False)
    fig = px.bar(ct_sal, x="company_type", y="median_lpa",
                 title="Median Salary by Company Type (LPA)",
                 color="median_lpa", color_continuous_scale="oranges",
                 text="job_count",
                 labels={"median_lpa": "Median Salary (LPA)", "company_type": "Company Type"})
    fig.update_traces(texttemplate="%{text} jobs", textposition="outside")
    fig.update_layout(showlegend=False, height=350)
    st.plotly_chart(fig, use_container_width=True)


def chart_role_distribution(df):
    counts = df["role_family"].value_counts().reset_index()
    counts.columns = ["role", "count"]
    fig = px.pie(counts, names="role", values="count",
                 title="Jobs by Role Family", hole=0.45)
    fig.update_layout(height=380)
    st.plotly_chart(fig, use_container_width=True)


def chart_city_distribution(df):
    counts = df["location_city"].value_counts().reset_index()
    counts.columns = ["city", "count"]
    counts = counts[counts["city"].str.strip() != ""].head(10)
    fig = px.bar(counts, x="city", y="count", title="Jobs by City",
                 color="count", color_continuous_scale="purples")
    fig.update_layout(showlegend=False, height=350)
    st.plotly_chart(fig, use_container_width=True)


def chart_source_breakdown(df):
    counts = df["source"].value_counts().reset_index()
    counts.columns = ["source", "count"]
    fig = px.bar(counts, x="source", y="count", title="Jobs by Source",
                 color="count", color_continuous_scale="reds")
    fig.update_layout(showlegend=False, height=300)
    st.plotly_chart(fig, use_container_width=True)


def chart_seniority(df):
    order = ["fresher", "junior", "mid", "senior", "staff", "unknown"]
    counts = df["seniority"].value_counts().reindex(order, fill_value=0).reset_index()
    counts.columns = ["seniority", "count"]
    fig = px.bar(counts, x="seniority", y="count", title="Jobs by Seniority",
                 color="count", color_continuous_scale="oranges")
    fig.update_layout(showlegend=False, height=300)
    st.plotly_chart(fig, use_container_width=True)


def salary_summary_table(df):
    sal_df = df[df["salary_mid_lpa"].notna() & (df["salary_mid_lpa"] > 0)]
    if sal_df.empty:
        return
    summary = sal_df.groupby("role_family")["salary_mid_lpa"].agg(
        Min="min", Median="median", Mean="mean", Max="max", Count="count"
    ).round(1).reset_index()
    summary.columns = ["Role", "Min LPA", "Median LPA", "Mean LPA", "Max LPA", "# Jobs"]
    st.dataframe(summary, use_container_width=True, hide_index=True)


# ── Main app ──────────────────────────────────────────────────────────────────
def main():
    st.title("🇮🇳 India AI/Data Engineering Job Market")
    st.caption("Live data from Naukri, Indeed, Glassdoor, Adzuna + more. Run `make collect` to refresh.")

    df = load_data()

    if df.empty:
        st.error("No data found. Run the pipeline first:")
        st.code(
            "python job-market\\src\\collect\\collect_naukri.py --query \"data engineer\" --location Bengaluru --max 30\n"
            "python job-market\\src\\process\\process_jobs.py\n"
            "python job-market\\src\\analyze\\skills_baseline.py"
        )
        st.stop()

    filtered = sidebar_filters(df)

    # ── KPI Row ───────────────────────────────────────────────────────────────
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Jobs", f"{len(filtered):,}")
    c2.metric("Companies", f"{filtered['company'].nunique():,}")
    c3.metric("Cities", f"{filtered['location_city'].nunique():,}")
    c4.metric("Data Sources", f"{filtered['source'].nunique():,}")

    sal_df = filtered[filtered["salary_mid_lpa"].notna() & (filtered["salary_mid_lpa"] > 0)]
    if not sal_df.empty:
        c5.metric("Avg Salary", f"₹{sal_df['salary_mid_lpa'].median():.1f} LPA")
    else:
        c5.metric("Salary Data", "Add Adzuna key")

    st.divider()

    # ── Tab layout ────────────────────────────────────────────────────────────
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Skills", "💰 Salary", "📍 Market", "📋 Jobs"])

    with tab1:
        st.subheader("Skills Analysis")
        col1, col2 = st.columns(2)
        with col1:
            chart_top_skills(filtered)
        with col2:
            chart_skills_by_role(filtered)

    with tab2:
        st.subheader("Salary Analysis")
        if sal_df.empty:
            st.info("""
            **No salary data yet.** To unlock salary charts:
            1. Register free at https://developer.adzuna.com/
            2. Add to `.env` file in project root:
               ```
               ADZUNA_APP_ID=your_id
               ADZUNA_APP_KEY=your_key
               ```
            3. Run: `python job-market\\src\\collect\\collect_adzuna.py --query "data engineer" --max 100`
            """)
        else:
            st.markdown("#### Salary Summary Table")
            salary_summary_table(filtered)
            st.divider()
            col1, col2 = st.columns(2)
            with col1:
                chart_salary_by_role(filtered)
            with col2:
                chart_salary_by_seniority(filtered)
            col3, col4 = st.columns(2)
            with col3:
                chart_salary_by_city(filtered)
            with col4:
                chart_salary_by_company_type(filtered)

    with tab3:
        st.subheader("Market Distribution")
        col1, col2 = st.columns(2)
        with col1:
            chart_role_distribution(filtered)
        with col2:
            chart_city_distribution(filtered)
        col3, col4 = st.columns(2)
        with col3:
            chart_seniority(filtered)
        with col4:
            chart_source_breakdown(filtered)

    with tab4:
        st.subheader("Job Listings")
        # Search box
        search = st.text_input("🔎 Search jobs", placeholder="e.g. Swiggy, RAG, Bengaluru...")
        show_df = filtered.copy()
        if search:
            mask = (
                show_df["title"].str.contains(search, case=False, na=False) |
                show_df["company"].str.contains(search, case=False, na=False) |
                show_df["location_city"].str.contains(search, case=False, na=False)
            )
            show_df = show_df[mask]

        display_cols = [c for c in [
            "company", "title", "role_family", "seniority",
            "location_city", "company_type", "salary_raw",
            "date_scraped", "source", "source_url"
        ] if c in show_df.columns]

        st.dataframe(
            show_df[display_cols].reset_index(drop=True),
            use_container_width=True,
            column_config={
                "source_url": st.column_config.LinkColumn("Link"),
                "salary_raw": st.column_config.TextColumn("Salary"),
            },
            height=500,
        )
        st.caption(f"Showing {len(show_df)} of {len(filtered)} jobs | Last updated: {df['date_scraped'].max()}")


if __name__ == "__main__":
    main()
