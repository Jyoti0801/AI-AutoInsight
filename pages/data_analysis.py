import os
import sys
from datetime import datetime

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
import plotly.express as px
import streamlit as st

from database.data_loader import load_dataset, numeric, resolve_columns
from database.nebula import (
    CYAN, BLUE, MINT, empty_state, footer, format_inr, inject_theme,
    insight_panel, kpi_grid, page_header, require_login, section, show_fig,
)

st.set_page_config(page_title="Data Analysis | AI-AutoInsight", page_icon="📊", layout="wide")
inject_theme()
require_login("Data Analysis")

page_header(
    "Data Analysis & Market Intelligence",
    "Filter the real used-car dataset and see every statistic and chart update.",
)

# ---------------------------------------------------------------------------
# Load data (specific error if the file or schema is wrong)
# ---------------------------------------------------------------------------
raw, data_path, error = load_dataset("used")
if raw is None:
    empty_state("Used-car dataset unavailable", error)
    st.stop()

cols = resolve_columns(raw, "used")
if cols["price"] is None:
    empty_state(
        "Price column not found",
        "Expected one of: sale_price, selling_price, price, price_inr. "
        f"Columns in {data_path.name}: {', '.join(map(str, raw.columns[:25]))}",
    )
    st.stop()

df = raw.copy()
for logical in ("price", "km", "year"):
    if cols[logical]:
        df[cols[logical]] = numeric(df, cols[logical])

MIN_GROUP = 20  # minimum records before a group's median is trusted

# ---------------------------------------------------------------------------
# A. Dataset overview (always on the full, unfiltered dataset)
# ---------------------------------------------------------------------------
section("Dataset overview", f"Source file: {data_path.name}")
kpi_grid([
    ("Rows", f"{len(raw):,}", ""),
    ("Columns", f"{raw.shape[1]:,}", ""),
    ("Duplicate rows", f"{int(raw.duplicated().sum()):,}", ""),
    ("Missing cells", f"{int(raw.isna().sum().sum()):,}", ""),
    ("Memory", f"{raw.memory_usage(deep=True).sum() / 1_048_576:,.1f} MB", ""),
])

with st.expander("Column data types"):
    st.dataframe(
        pd.DataFrame({"Column": raw.columns, "Type": raw.dtypes.astype(str).values,
                      "Missing": raw.isna().sum().values}),
        use_container_width=True, hide_index=True,
    )

# ---------------------------------------------------------------------------
# B. Filters (only for columns that really exist)
# ---------------------------------------------------------------------------
st.sidebar.markdown("### Filters")
if st.sidebar.button("Reset filters", use_container_width=True):
    for key in [k for k in st.session_state if str(k).startswith("da_")]:
        del st.session_state[key]
    st.rerun()

mask = pd.Series(True, index=df.index)

for logical, label in (("brand", "Brand"), ("fuel", "Fuel type"),
                       ("transmission", "Transmission"), ("body", "Body type"),
                       ("city", "City")):
    col = cols[logical]
    if col:
        options = sorted(df[col].dropna().astype(str).unique())
        chosen = st.sidebar.multiselect(label, options, key=f"da_{logical}")
        if chosen:
            mask &= df[col].astype(str).isin(chosen)

if cols["name"]:
    text = st.sidebar.text_input("Model name contains", key="da_name")
    if text.strip():
        mask &= df[cols["name"]].astype(str).str.contains(text.strip(), case=False, na=False)


def range_filter(logical, label, step=None):
    """Return a boolean mask for a slider range (all True if untouched)."""
    col = cols[logical]
    if not col:
        return pd.Series(True, index=df.index)
    values = df[col].dropna()
    if values.empty or values.min() == values.max():
        return pd.Series(True, index=df.index)
    lo, hi = float(values.min()), float(values.max())
    chosen = st.sidebar.slider(label, lo, hi, (lo, hi), step=step, key=f"da_{logical}_range")
    if chosen == (lo, hi):
        return pd.Series(True, index=df.index)
    return df[col].between(chosen[0], chosen[1])


mask &= range_filter("price", "Price range (INR)")
mask &= range_filter("year", "Manufacturing year", step=1.0)
mask &= range_filter("km", "Odometer (km)")

data = df[mask]
if data.empty:
    empty_state("No vehicles match these filters", "Widen the filters or press Reset filters in the sidebar.")
    st.stop()

price = data[cols["price"]]
positive = price[price > 0].dropna()

# ---------------------------------------------------------------------------
# KPI cards (filtered)
# ---------------------------------------------------------------------------
section("Filtered market snapshot", f"{len(data):,} of {len(df):,} vehicles selected")
kpis = [("Vehicles", f"{len(data):,}", ""),
        ("Median price", format_inr(positive.median()) if len(positive) else "N/A", "listed sale price")]
if cols["year"] and data[cols["year"]].notna().any():
    kpis.append(("Average age", f"{datetime.now().year - data[cols['year']].mean():.1f} yrs",
                 "current year minus manufacturing year"))
if cols["fuel"] and data[cols["fuel"]].notna().any():
    kpis.append(("Most common fuel", str(data[cols["fuel"]].mode().iloc[0]), ""))
if cols["brand"]:
    kpis.append(("Brands", f"{data[cols['brand']].nunique():,}", ""))
kpi_grid(kpis)

tab_price, tab_feat, tab_stats, tab_out = st.tabs(
    ["Price analysis", "Feature analysis", "Statistics & data quality", "Insights & export"]
)

price_label = f"{cols['price']} (INR)"


def group_median(group_col, top=15, ascending=False):
    g = (data.assign(_p=price)[data[cols["price"]] > 0]
         .groupby(group_col)["_p"].agg(median="median", count="size").reset_index())
    g = g[g["count"] >= MIN_GROUP]
    return g.sort_values("median", ascending=ascending).head(top)


# ---------------------------------------------------------------------------
# C. Price analysis
# ---------------------------------------------------------------------------
with tab_price:
    c1, c2 = st.columns(2)
    with c1:
        if len(positive) >= 10:
            fig = px.histogram(positive, nbins=45, title="Price distribution")
            fig.update_traces(marker_color=CYAN)
            fig.update_layout(showlegend=False, xaxis_title=price_label, yaxis_title="Vehicles")
            show_fig(fig)
    with c2:
        if len(positive) >= 10:
            fig = px.box(positive, points="outliers", title="Price spread and outliers")
            fig.update_traces(marker_color=BLUE)
            fig.update_layout(showlegend=False, yaxis_title=price_label, xaxis_title="")
            show_fig(fig)

    c3, c4 = st.columns(2)
    with c3:
        if cols["brand"]:
            g = group_median(cols["brand"]).sort_values("median")
            if len(g) >= 2:
                fig = px.bar(g, x="median", y=cols["brand"], orientation="h", custom_data=["count"],
                             title=f"Median price by brand (min {MIN_GROUP} vehicles)")
                fig.update_traces(marker_color=MINT,
                                  hovertemplate="%{y}<br>Median: %{x:,.0f}<br>Vehicles: %{customdata[0]:,}<extra></extra>")
                fig.update_layout(xaxis_title=price_label, yaxis_title="")
                show_fig(fig, 460)
            else:
                st.info(f"No brand has {MIN_GROUP}+ vehicles in the current selection.")
    with c4:
        if cols["fuel"]:
            g = group_median(cols["fuel"], ascending=False)
            if len(g) >= 2:
                fig = px.bar(g, x=cols["fuel"], y="median", custom_data=["count"],
                             title=f"Median price by fuel type (min {MIN_GROUP} vehicles)")
                fig.update_traces(marker_color=BLUE,
                                  hovertemplate="%{x}<br>Median: %{y:,.0f}<br>Vehicles: %{customdata[0]:,}<extra></extra>")
                fig.update_layout(yaxis_title=price_label, xaxis_title="")
                show_fig(fig, 460)

    c5, c6 = st.columns(2)
    with c5:
        if cols["year"]:
            t = (data[data[cols["price"]] > 0].groupby(cols["year"])[cols["price"]]
                 .agg(median="median", count="size").reset_index())
            t = t[t["count"] >= 5].sort_values(cols["year"])
            if len(t) >= 3:
                fig = px.line(t, x=cols["year"], y="median", markers=True, custom_data=["count"],
                              title="Median price by manufacturing year (min 5 vehicles per year)")
                fig.update_traces(line_color=CYAN,
                                  hovertemplate="Year %{x}<br>Median: %{y:,.0f}<br>Vehicles: %{customdata[0]:,}<extra></extra>")
                fig.update_layout(yaxis_title=price_label, xaxis_title="Manufacturing year")
                show_fig(fig)
    with c6:
        if cols["km"]:
            s = data[[cols["km"], cols["price"]]].dropna()
            s = s[s[cols["price"]] > 0]
            if len(s) >= 10:
                s = s.sample(min(len(s), 2000), random_state=7)
                fig = px.scatter(s, x=cols["km"], y=cols["price"], opacity=0.55,
                                 title=f"Price vs odometer (sample of {len(s):,})")
                fig.update_traces(marker_color=CYAN)
                fig.update_layout(xaxis_title="Odometer (km)", yaxis_title=price_label)
                show_fig(fig)

    if cols["transmission"]:
        t = data[data[cols["price"]] > 0]
        if t[cols["transmission"]].nunique() >= 2:
            fig = px.box(t, x=cols["transmission"], y=cols["price"], title="Price by transmission")
            fig.update_layout(xaxis_title="", yaxis_title=price_label)
            show_fig(fig)

    if cols["brand"]:
        st.markdown(f"**Highest and lowest median price by brand** (brands with at least {MIN_GROUP} vehicles)")
        top = group_median(cols["brand"], 5, False)
        bottom = group_median(cols["brand"], 5, True)
        l, r = st.columns(2)
        for holder, frame, title in ((l, top, "Highest"), (r, bottom, "Lowest")):
            with holder:
                st.caption(title)
                if frame.empty:
                    st.write("Not enough data.")
                else:
                    show = frame.rename(columns={"median": "Median price (INR)", "count": "Vehicles"})
                    st.dataframe(show, hide_index=True, use_container_width=True)

# ---------------------------------------------------------------------------
# D. Feature analysis
# ---------------------------------------------------------------------------
numeric_cols = [c for c in data.select_dtypes("number").columns
                if data[c].nunique() > 1 and "id" not in str(c).lower().split("_")]
cat_cols = [c for c in data.columns if data[c].dtype == object and 1 < data[c].nunique() <= 200]

with tab_feat:
    a, b = st.columns(2)
    with a:
        if numeric_cols:
            pick = st.selectbox("Numeric feature", numeric_cols, key="da_num_pick")
            fig = px.histogram(data, x=pick, nbins=40, title=f"Distribution of {pick}")
            fig.update_traces(marker_color=BLUE)
            show_fig(fig)
    with b:
        if cat_cols:
            pick = st.selectbox("Categorical feature", cat_cols, key="da_cat_pick")
            freq = data[pick].astype(str).value_counts().head(15).sort_values().reset_index()
            freq.columns = [pick, "Vehicles"]
            fig = px.bar(freq, x="Vehicles", y=pick, orientation="h", title=f"Most frequent {pick}")
            fig.update_traces(marker_color=MINT)
            show_fig(fig)

    section("Correlation heatmap",
            "Pearson correlation of numeric columns. Identifier-like and constant columns are excluded. "
            "Correlation does not prove one feature causes another.")
    corr_cols = (data[numeric_cols].isna().mean().sort_values().index[:15].tolist()
                 if numeric_cols else [])
    if len(corr_cols) >= 2:
        corr = data[corr_cols].corr()
        fig = px.imshow(corr, zmin=-1, zmax=1, text_auto=".2f", aspect="auto",
                        color_continuous_scale=[[0, "#3987FF"], [0.5, "#0B1728"], [1, "#00D9FF"]])
        show_fig(fig, 520)
    else:
        st.info("Not enough numeric columns for a correlation matrix.")

    section("Missing values", "Percentage of missing cells per column (full dataset).")
    miss = (raw.isna().mean() * 100).round(2)
    miss = miss[miss > 0].sort_values().reset_index()
    miss.columns = ["Column", "Missing %"]
    if miss.empty:
        st.success("No missing values in this dataset.")
    else:
        fig = px.bar(miss, x="Missing %", y="Column", orientation="h")
        fig.update_traces(marker_color="#FBBF24")
        show_fig(fig, max(300, 26 * len(miss) + 80))

    section("Outlier analysis",
            "Method: IQR rule. A value is an outlier if it is below Q1 - 1.5 x IQR or above Q3 + 1.5 x IQR.")
    if numeric_cols:
        out_pick = st.selectbox("Column to check", numeric_cols, key="da_out_pick")
        s = data[out_pick].dropna()
        q1, q3 = s.quantile(0.25), s.quantile(0.75)
        iqr = q3 - q1
        lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        n_out = int(((s < lo) | (s > hi)).sum())
        kpi_grid([("Outliers", f"{n_out:,}", f"{n_out / max(len(s), 1) * 100:.1f}% of values"),
                  ("Lower fence", f"{lo:,.2f}", ""), ("Upper fence", f"{hi:,.2f}", "")])

# ---------------------------------------------------------------------------
# E. Statistics and data quality
# ---------------------------------------------------------------------------
with tab_stats:
    if numeric_cols:
        stats = data[numeric_cols].describe(percentiles=[0.05, 0.25, 0.5, 0.75, 0.95]).T
        stats["missing %"] = (data[numeric_cols].isna().mean() * 100).round(2)
        stats = stats.rename(columns={"50%": "median", "std": "std dev"}).round(2)
        st.dataframe(stats, use_container_width=True)
        st.caption("Computed on the filtered selection. Percentiles: 5th, 25th, 50th (median), 75th, 95th.")
    else:
        stats = pd.DataFrame()

    if cat_cols:
        grp = st.selectbox("Group price summary by", cat_cols, key="da_group_pick")
        g = (data[data[cols["price"]] > 0].groupby(grp)[cols["price"]]
             .agg(Vehicles="size", Mean="mean", Median="median", Min="min", Max="max")
             .sort_values("Vehicles", ascending=False).head(30).round(0))
        st.dataframe(g, use_container_width=True)

# ---------------------------------------------------------------------------
# F + G. Insights and export
# ---------------------------------------------------------------------------
with tab_out:
    insights = []
    if cols["fuel"]:
        g = group_median(cols["fuel"], 10, False)
        if len(g) >= 2:
            hi, lo = g.iloc[0], g.iloc[-1]
            insights.append(
                f"Among fuel types with {MIN_GROUP}+ vehicles, {hi[cols['fuel']]} has the highest median "
                f"listed price ({format_inr(hi['median'])}) and {lo[cols['fuel']]} the lowest ({format_inr(lo['median'])})."
            )
    if cols["km"]:
        pair = data[[cols["km"], cols["price"]]].dropna()
        if len(pair) >= 30 and pair[cols["km"]].nunique() > 1:
            rho = pair.corr(method="spearman").iloc[0, 1]
            if rho < 0:
                insights.append(
                    f"In this selection, lower odometer readings go with higher prices "
                    f"(Spearman correlation {rho:.2f}). This is an association, not proof of cause."
                )
            else:
                insights.append(
                    f"In this selection, higher odometer readings go with higher prices "
                    f"(Spearman correlation {rho:.2f}); age or brand mix may explain this."
                )
    if cols["year"]:
        yr = data[[cols["year"], cols["price"]]].dropna()
        if len(yr) >= 30 and yr[cols["year"]].nunique() > 1:
            rho = yr.corr(method="spearman").iloc[0, 1]
            insights.append(f"Manufacturing year and price have a Spearman correlation of {rho:.2f} in this selection.")
    if len(positive) >= 10:
        q1, q3 = positive.quantile(0.25), positive.quantile(0.75)
        n_out = int(((positive < q1 - 1.5 * (q3 - q1)) | (positive > q3 + 1.5 * (q3 - q1))).sum())
        insights.append(f"{n_out:,} vehicles ({n_out / len(positive) * 100:.1f}%) are price outliers by the IQR rule.")
    insight_panel(insights, "Calculated observations")

    section("Export", "Downloads are generated in memory. Your original and cleaned files are never overwritten.")
    d1, d2 = st.columns(2)
    with d1:
        st.download_button("Download filtered dataset (CSV)", data.to_csv(index=False).encode("utf-8"),
                           file_name="ai_autoinsight_filtered_data.csv", mime="text/csv",
                           use_container_width=True)
    with d2:
        if not stats.empty:
            st.download_button("Download statistics summary (CSV)", stats.to_csv().encode("utf-8"),
                               file_name="ai_autoinsight_statistics.csv", mime="text/csv",
                               use_container_width=True)

footer()