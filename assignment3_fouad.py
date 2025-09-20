
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="Education Levels – Interactive", layout="wide")

# ---------------------------
# Data loading
# ---------------------------
@st.cache_data
def load_data(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    df["Town"] = df["Town"].astype(str).str.strip()
    if "refArea" in df.columns:
        df["refArea"] = df["refArea"].astype(str).str.strip()
    return df

DATA_PATH = "data1.csv"
if not Path(DATA_PATH).exists():
    st.error(f"Could not find {DATA_PATH}. Put it in the same folder as this app.")
    st.stop()

df = load_data(DATA_PATH)

# ---------------------------
# Shared config
# ---------------------------
edu_cols = [
    "PercentageofEducationlevelofresidents-illeterate",
    "PercentageofSchooldropout",
    "PercentageofEducationlevelofresidents-university",
    "PercentageofEducationlevelofresidents-secondary",
    "PercentageofEducationlevelofresidents-intermediate",
    "PercentageofEducationlevelofresidents-vocational",
    "PercentageofEducationlevelofresidents-elementary",
    "PercentageofEducationlevelofresidents-highereducation",
]

labels = {
    "PercentageofEducationlevelofresidents-illeterate": "Illiterate",
    "PercentageofSchooldropout": "School dropout",
    "PercentageofEducationlevelofresidents-university": "University",
    "PercentageofEducationlevelofresidents-secondary": "Secondary",
    "PercentageofEducationlevelofresidents-intermediate": "Intermediate",
    "PercentageofEducationlevelofresidents-vocational": "Vocational",
    "PercentageofEducationlevelofresidents-elementary": "Elementary",
    "PercentageofEducationlevelofresidents-highereducation": "Higher education",
}

def to_numeric_col(s: pd.Series) -> pd.Series:
    s = s.astype(str).str.replace("%","", regex=False).str.replace(",",".", regex=False).str.strip()
    return pd.to_numeric(s, errors="coerce")

def clean_values_row(row: pd.Series) -> pd.Series:
    vals = to_numeric_col(row).fillna(0)
    if vals.max() <= 1.5:  # 0–1 fractions → %
        vals = vals * 100.0
    total = vals.sum()
    if total > 0:
        vals = vals / total * 100.0
    return vals

def pretty_ref(name: str) -> str:
    if isinstance(name, str) and name.startswith("http"):
        tail = name.rstrip("/").split("/")[-1]
        return tail.replace("_"," ")
    return name

# Precompute cleaned copy for district aggregation (each town sums to 100%)
num = pd.DataFrame({c: to_numeric_col(df[c]) for c in edu_cols})
scaled = num.copy()
needs_scale = scaled.max(axis=1).le(1.5)
scaled.loc[needs_scale, :] = scaled.loc[needs_scale, :]*100.0
row_sums = scaled.sum(axis=1).replace(0, 1)
scaled = scaled.div(row_sums, axis=0)*100.0

df_clean = df.copy()
for c in edu_cols:
    df_clean[c] = scaled[c].fillna(0)
if "refArea" in df_clean.columns:
    df_clean["DistrictName"] = df_clean["refArea"].map(pretty_ref)
else:
    df_clean["DistrictName"] = "Unknown"

# ---------------------------
# Page header
# ---------------------------
st.title("Education Levels – Interactive Visualizations")
st.write("Explore distributions by **Town** and the aggregated profile by **District**. "
         "All values are normalized to sum to 100%.")

# ---------------------------
# Two charts side-by-side
# ---------------------------
col1, col2 = st.columns(2)

# ----- Chart 1: Pie by Town -----
with col1:
    st.subheader("Distribution by Town (Pie)")
    towns = sorted(df["Town"].dropna().unique())
    if len(towns) == 0:
        st.warning("No towns found.")
    else:
        town = st.selectbox("Choose a town:", towns, key="town_select")
        row = df.loc[df["Town"].str.casefold() == str(town).casefold(), edu_cols]
        if row.empty:
            st.warning("No data for the selected town.")
        else:
            vals = clean_values_row(row.iloc[0])
            data = pd.DataFrame({
                "Education Level": [labels[c] for c in edu_cols],
                "Percentage": vals.values
            })
            fig1 = px.pie(
                data, names="Education Level", values="Percentage",
                title=f"Education Levels in {town}", hole=0.25
            )
            fig1.update_traces(
                textposition="inside",
                textinfo="percent+label",
                hovertemplate="%{label}: %{value:.2f}%<extra></extra>"
            )
            fig1.update_layout(legend_title_text="Education Level",
                               margin=dict(l=10, r=10, t=60, b=10))
            st.plotly_chart(fig1, use_container_width=True)
            st.caption("Values normalized to 100%.")

# ----- Chart 2: Stacked bar (single column) by District -----
with col2:
    st.subheader("Aggregated Profile by District (Stacked Column)")
    districts = sorted(d for d in df_clean["DistrictName"].dropna().unique())
    if len(districts) == 0:
        st.warning("No districts found.")
    else:
        district = st.selectbox("Choose a district:", districts, key="district_select")
        agg_method = st.radio("Aggregate:", ["Mean", "Median"], horizontal=True)
        sort_desc = st.checkbox("Sort categories by share (descending)", value=True)

        sub = df_clean.loc[df_clean["DistrictName"].str.casefold() == str(district).casefold(), edu_cols]
        n_towns = len(sub)
        if n_towns == 0:
            st.warning("No towns for the selected district.")
        else:
            vec = sub.mean(axis=0) if agg_method == "Mean" else sub.median(axis=0)
            data2 = pd.DataFrame({
                "Education Level": [labels[c] for c in edu_cols],
                "Percentage": vec.values
            })
            if sort_desc:
                data2 = data2.sort_values("Percentage", ascending=False)
            data2["_x"] = ""  # single stacked bar anchor

            title = f"Education Levels in {district} — {agg_method} across towns (n={n_towns})"
            fig2 = px.bar(
                data2, x="_x", y="Percentage", color="Education Level",
                text="Percentage", title=title
            )
            fig2.update_traces(texttemplate='%{text:.1f}%', textposition="inside")
            fig2.update_layout(
                xaxis_title="", yaxis_title="Percentage", barmode="stack",
                yaxis=dict(range=[0, 100]),
                margin=dict(l=10, r=10, t=70, b=10),
                legend_title_text="Education Level"
            )
            st.plotly_chart(fig2, use_container_width=True)
            st.caption("Each town is cleaned & normalized to 100% before aggregating.")