"""
database/advisor_engine.py
Rule-based answer engine for the AI Car Advisor page.

How it works (easy to explain in a viva):
  1. The question is lower-cased and checked for keywords (intent detection).
  2. The matching function calculates the answer from the real dataset with
     pandas - medians, counts, correlations.
  3. The function returns {"text": ..., "table": DataFrame or None}.

No numbers are invented: if the data needed for an answer is missing, the
answer says so. No external API or credentials are used.

This module does not import Streamlit, so it can be tested on its own.
"""

import re

import pandas as pd

MIN_GROUP = 5          # groups smaller than this are not compared
MIN_ROWS_FOR_CORR = 50  # correlations need a reasonable sample

PRICE_WORDS = ("price", "cost", "expensive", "cheap", "worth", "median",
               "average", "costly")

HELP_TEXT = (
    "I can answer questions that can be calculated from the project's data. "
    "Try one of these:\n\n"
    "- **Budget:** \"Show diesel cars under 6 lakh\"\n"
    "- **Fuel type:** \"How do prices differ by fuel type?\"\n"
    "- **Brand:** \"What is the median price of Maruti?\"\n"
    "- **Price drivers:** \"Which features are associated with price?\"\n"
    "- **Predictions:** \"What does a predicted price mean?\"\n"
    "- **Maintenance:** \"What does the maintenance risk output mean?\"\n"
    "- **EV data:** \"Tell me about the EV range and battery data\"\n"
    "- **Dataset:** \"Give me a dataset overview\""
)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def inr(value):
    """Short Indian-currency text, e.g. 450000 -> '₹4.50 lakh'."""
    value = float(value)
    if value >= 1e7:
        return f"₹{value / 1e7:.2f} crore"
    if value >= 1e5:
        return f"₹{value / 1e5:.2f} lakh"
    return f"₹{value:,.0f}"


def _col(cols, key):
    return cols.get(key) if cols else None


def _prepare(df, cols):
    """Copy the data and make price, odometer and year numeric."""
    df = df.copy()
    for key in ("price", "km", "year"):
        c = _col(cols, key)
        if c and c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    price = _col(cols, "price")
    if price:
        df = df[df[price] > 0]
    return df


def _find_values(question, series):
    """Values of a column (e.g. brands) that are mentioned in the question."""
    found = []
    for value in sorted(series.dropna().astype(str).unique(), key=len, reverse=True):
        if len(value) < 2:
            continue
        pattern = r"(?<![a-z0-9])" + re.escape(value.lower()) + r"(?![a-z0-9])"
        if re.search(pattern, question):
            found.append(value)
    return found


def _spearman_with_price(df, cols):
    """Spearman correlation of numeric columns with price (sorted by size)."""
    price = _col(cols, "price")
    numeric = df.select_dtypes("number")
    keep = [
        c for c in numeric.columns
        if c != price and numeric[c].nunique() > 1 and numeric[c].nunique() < len(numeric)
    ]
    if not price or len(df) < MIN_ROWS_FOR_CORR or not keep:
        return pd.Series(dtype=float)
    result = numeric[keep].corrwith(df[price], method="spearman").dropna()
    return result.reindex(result.abs().sort_values(ascending=False).index)


def parse_budget(question):
    """
    Find a maximum budget such as 'under 6 lakh' or 'below 500000'.
    Returns (amount_in_inr, None), (None, error_message) or (None, None).
    """
    pattern = (
        r"(?:under|below|within|upto|up to|less than|maximum|max|budget(?: of| is)?)"
        r"\s*(?:rs\.?|inr|₹)?\s*([0-9][0-9,]*\.?[0-9]*)\s*"
        r"(crores?|cr|lakhs?|lacs?|thousand|k)?\b"
    )
    m = re.search(pattern, question)
    if not m:
        return None, None
    number = float(m.group(1).replace(",", "").rstrip("."))
    unit = m.group(2)
    multipliers = {"crore": 1e7, "crores": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5,
                   "lac": 1e5, "lacs": 1e5, "thousand": 1e3, "k": 1e3}
    if unit:
        return number * multipliers[unit], None
    if number < 1000:
        return None, (
            f"I could not tell whether {number:g} means lakh or rupees. "
            "Please include the unit, for example \"under 6 lakh\" or \"under 600000\"."
        )
    return number, None


# ---------------------------------------------------------------------------
# Answer functions
# ---------------------------------------------------------------------------
def _answer_budget(q, df, cols, budget):
    price = _col(cols, "price")
    pool = df[df[price] <= budget]
    applied = [f"price up to {inr(budget)}"]

    for key, label in (("fuel", "fuel"), ("transmission", "transmission"), ("brand", "brand")):
        c = _col(cols, key)
        if c:
            hits = _find_values(q, df[c])
            if hits:
                pool = pool[pool[c].astype(str).isin(hits)]
                applied.append(f"{label}: {', '.join(hits)}")

    if pool.empty:
        return {
            "text": (
                f"No vehicles in the dataset match: {'; '.join(applied)}. "
                f"The lowest listed price in the dataset is {inr(df[price].min())}. "
                "Try a higher budget or fewer conditions."
            ),
            "table": None,
        }

    year, km = _col(cols, "year"), _col(cols, "km")
    sort_cols, ascending = [], []
    if year:
        sort_cols.append(year); ascending.append(False)
    if km:
        sort_cols.append(km); ascending.append(True)
    shown = pool.sort_values(sort_cols, ascending=ascending) if sort_cols else pool

    wanted = [("name", "Vehicle"), ("brand", "Brand"), ("year", "Year"), ("fuel", "Fuel"),
              ("transmission", "Transmission"), ("km", "Odometer (km)"), ("price", "Price (INR)")]
    pick = {cols[k]: label for k, label in wanted if _col(cols, k)}
    table = shown[list(pick)].head(8).rename(columns=pick)

    order_note = "newest first, then lowest odometer" if sort_cols else "dataset order"
    return {
        "text": (
            f"**{len(pool):,}** vehicles in the dataset match ({'; '.join(applied)}). "
            f"The 8 shown are sorted {order_note}. These are historical records, "
            "not live listings."
        ),
        "table": table,
    }


def _answer_fuel(df, cols):
    price, fuel = _col(cols, "price"), _col(cols, "fuel")
    if not (price and fuel):
        return {"text": "The dataset has no usable fuel-type or price column, so I cannot compare them.", "table": None}
    g = (df.groupby(fuel)[price].agg(median="median", count="size").reset_index())
    small = int((g["count"] < MIN_GROUP).sum())
    g = g[g["count"] >= MIN_GROUP].sort_values("median", ascending=False)
    if len(g) < 2:
        return {"text": f"Fewer than two fuel types have at least {MIN_GROUP} records, so a comparison would not be reliable.", "table": None}
    top, bottom = g.iloc[0], g.iloc[-1]
    text = (
        f"By median listed price, **{top[fuel]}** is highest ({inr(top['median'])}, "
        f"{int(top['count']):,} vehicles) and **{bottom[fuel]}** is lowest "
        f"({inr(bottom['median'])}, {int(bottom['count']):,} vehicles). "
        "Fuel type is only one of several factors, so this is a comparison of groups, not a cause."
    )
    if small:
        text += f" {small} fuel type(s) with fewer than {MIN_GROUP} records were left out."
    table = g.rename(columns={fuel: "Fuel type", "median": "Median price (INR)", "count": "Vehicles"})
    table["Median price (INR)"] = table["Median price (INR)"].round(0).astype(int)
    return {"text": text, "table": table}


def _answer_brand(q, df, cols, brands):
    price, brand = _col(cols, "price"), _col(cols, "brand")
    rows = []
    for b in brands[:4]:
        s = df.loc[df[brand].astype(str) == b, price]
        rows.append({"Brand": b, "Vehicles": len(s), "Median price (INR)": int(s.median()),
                     "Lowest (INR)": int(s.min()), "Highest (INR)": int(s.max())})
    table = pd.DataFrame(rows)
    overall = df[price].median()
    parts = []
    for r in rows:
        diff = (r["Median price (INR)"] / overall - 1) * 100
        side = "above" if diff >= 0 else "below"
        note = "" if r["Vehicles"] >= MIN_GROUP else f" (only {r['Vehicles']} records, so treat with caution)"
        parts.append(
            f"**{r['Brand']}**: median {inr(r['Median price (INR)'])}, "
            f"{abs(diff):.0f}% {side} the dataset median of {inr(overall)}{note}."
        )
    return {"text": " ".join(parts), "table": table}


def _answer_features(df, cols):
    corr = _spearman_with_price(df, cols)
    if corr.empty:
        return {"text": "There are not enough numeric columns or rows to measure associations with price.", "table": None}
    top = corr.head(6)
    table = pd.DataFrame({
        "Feature": top.index,
        "Spearman correlation with price": top.values.round(2),
        "Direction": ["higher value, higher price" if v > 0 else "higher value, lower price" for v in top.values],
    })
    return {
        "text": (
            "These numeric columns have the strongest rank (Spearman) correlation with listed price "
            "in this dataset. A correlation shows association only, not cause. "
            "For how the trained model uses each feature in a prediction, open the SHAP Explainability page."
        ),
        "table": table,
    }


def _answer_prediction(df, cols):
    lines = [
        "I cannot see the specific estimate you got, but here is how to read one:",
        "",
        "- The estimate comes from a trained model. It compares the details you entered "
        "with the vehicles it learned from.",
        "- A price comes out **higher than you expect** when your inputs (newer year, lower odometer, "
        "brand or body segment, fuel type) resemble vehicles that were listed at higher prices.",
        "- It is a statistical estimate, not a dealer quote or an inspection-based valuation.",
        "- The Price Prediction page shows comparable vehicles; the SHAP Explainability page shows "
        "which features pushed the estimate up or down.",
    ]
    corr = _spearman_with_price(df, cols)
    facts = []
    for key, label in (("year", "manufacturing year"), ("km", "odometer reading")):
        c = _col(cols, key)
        if c in corr.index:
            facts.append(f"{label} vs price: Spearman correlation {corr[c]:.2f}")
    if facts:
        lines += ["", "In this dataset: " + "; ".join(facts) + "."]
    return {"text": "\n".join(lines), "table": None}


def _answer_risk(df, cols):
    risk = _col(cols, "risk")
    explain = (
        "The maintenance-risk label (Low, Moderate or High) is a category assigned in the project dataset. "
        "It describes a statistical grouping of vehicles and is **not** a mechanical inspection or diagnosis."
    )
    if not risk:
        return {"text": explain + " The loaded dataset does not contain a risk column, so I cannot show a distribution.", "table": None}
    counts = df[risk].fillna("Unknown").astype(str).str.strip().str.title().value_counts()
    table = pd.DataFrame({"Risk category": counts.index, "Vehicles": counts.values,
                          "Share (%)": (counts.values / counts.sum() * 100).round(1)})
    return {"text": explain, "table": table}


def _answer_ev(ev, ecols):
    if ev is None:
        return {"text": "The EV dataset is not available, so I cannot answer EV questions.", "table": None}
    ev = ev.copy()
    rows, lines = [], [f"The EV dataset has **{len(ev):,}** records."]
    for key, label, unit in (("battery", "Battery capacity", "kWh"), ("range", "Range", "km"),
                             ("motor", "Motor power", "kW"), ("energy", "Energy consumption", "kWh/km"),
                             ("price", "Price", "lakh INR")):
        c = _col(ecols, key)
        if c and c in ev.columns:
            s = pd.to_numeric(ev[c], errors="coerce").dropna()
            if len(s):
                rows.append({"Measure": f"{label} ({unit})", "Median": round(s.median(), 2),
                             "Minimum": round(s.min(), 2), "Maximum": round(s.max(), 2)})
    rng, name = _col(ecols, "range"), _col(ecols, "name")
    if rng and name and rng in ev.columns:
        ev[rng] = pd.to_numeric(ev[rng], errors="coerce")
        if ev[rng].notna().any():
            best = ev.loc[ev[rng].idxmax()]
            lines.append(f"The longest range is {best[rng]:,.0f} km ({best[name]}).")
    if not rows:
        return {"text": " ".join(lines) + " No battery, range or motor columns were recognised.", "table": None}
    lines.append("EV prices are in lakh INR and are not comparable with used-car prices in INR.")
    return {"text": " ".join(lines), "table": pd.DataFrame(rows)}


def _answer_overview(df, cols, ev):
    price, brand, fuel, year = (_col(cols, k) for k in ("price", "brand", "fuel", "year"))
    parts = [f"The used-car dataset has **{len(df):,}** vehicles with valid prices."]
    if price:
        parts.append(f"Median listed price is {inr(df[price].median())}.")
    if brand:
        parts.append(f"{df[brand].nunique():,} brands are covered.")
    if fuel:
        parts.append(f"Fuel types: {', '.join(sorted(df[fuel].dropna().astype(str).unique())[:8])}.")
    if year and df[year].notna().any():
        parts.append(f"Manufacturing years run from {int(df[year].min())} to {int(df[year].max())}.")
    if ev is not None:
        parts.append(f"The EV dataset has {len(ev):,} records.")
    return {"text": " ".join(parts), "table": None}


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------
def answer(question, used, ucols, ev=None, ecols=None):
    """Return {"text": str, "table": DataFrame | None} for a user question."""
    q = (question or "").lower().strip()
    if not q:
        return {"text": HELP_TEXT, "table": None}
    if used is None or not _col(ucols, "price"):
        return {"text": "The used-car dataset or its price column is unavailable, so I cannot answer from data. "
                        "Check the Dataset Status section of the Admin Dashboard.", "table": None}

    df = _prepare(used, ucols)
    if df.empty:
        return {"text": "The used-car dataset has no rows with a valid price.", "table": None}

    budget, budget_error = parse_budget(q)
    if budget_error:
        return {"text": budget_error, "table": None}
    if budget is not None:
        return _answer_budget(q, df, ucols, budget)

    if any(w in q for w in ("predict", "estimate", "shap", "explain", "why is", "why was", "higher than expected")):
        return _answer_prediction(df, ucols)
    if "maintenance" in q or "risk" in q:
        return _answer_risk(df, ucols)
    if re.search(r"\bevs?\b|electric vehicle|battery|driving range|\brange\b", q):
        return _answer_ev(ev, ecols)
    if "price" in q and re.search(r"feature|factor|influenc|affect|associat|correlat|depend|determin|drive", q):
        return _answer_features(df, ucols)

    fuel = _col(ucols, "fuel")
    if fuel and ("fuel" in q or (len(_find_values(q, df[fuel])) >= 2 and any(w in q for w in PRICE_WORDS))):
        return _answer_fuel(df, ucols)

    brand = _col(ucols, "brand")
    if brand and any(w in q for w in PRICE_WORDS):
        brands = _find_values(q, df[brand])
        if brands:
            return _answer_brand(q, df, ucols, brands)

    if re.search(r"dataset|how many|records|rows|summary|overview", q):
        return _answer_overview(df, ucols, ev)

    return {"text": "I could not match that to something I can calculate from the data.\n\n" + HELP_TEXT, "table": None}