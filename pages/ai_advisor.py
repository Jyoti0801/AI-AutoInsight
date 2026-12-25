import html
import os
import re
import sys
import time
from pathlib import Path

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import pandas as pd
import streamlit as st

MIN_GROUP = 5          # groups smaller than this are not compared
MIN_ROWS_FOR_CORR = 50  # correlations need a reasonable sample

PRICE_WORDS = ("price", "cost", "expensive", "cheap", "worth", "median",
               "average", "costly")

HELP_TEXT = (
    "I answer from the project's real car data, and I will tell you when something is not in it. "
    "Try one of these:\n\n"
    "- **Find a car:** \"Show diesel cars under 6 lakh\" or \"Recommend a family car\"\n"
    "- **Compare:** \"Compare swift and i20\" or \"Petrol vs diesel\"\n"
    "- **A selected car:** \"Is this car worth its asking price?\" (select a car first)\n"
    "- **Before you buy:** \"Tips before buying a used car\"\n"
    "- **Fuel type:** \"How do prices differ by fuel type?\"\n"
    "- **Brand:** \"What is the median price of Maruti?\"\n"
    "- **Price drivers:** \"Which features are associated with price?\"\n"
    "- **Predictions:** \"What does a predicted price mean?\"\n"
    "- **Maintenance:** \"What does the maintenance risk output mean?\"\n"
    "- **EV data:** \"Tell me about the EV range and battery data\"\n"
    "- **Dataset:** \"Give me a dataset overview\"\n"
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


# ===========================================================================
# EXTENDED ADVISOR ENGINE
# Same approach as answer(): everything is calculated from the project's data.
# No generative model is used and nothing is invented. When the data cannot
# answer a question the advisor says so.
# ===========================================================================
CURRENT_YEAR = pd.Timestamp.now().year
MAX_CARDS = 4

FAMILY_BODIES = ("suv", "sedan", "luxury suv", "luxury sedan")
USAGE_RULES = {
    "city": {
        "label": "City driving", "bodies": ("hatchback",), "fuels": (), "owners_max": None,
        "sort": (("km", True), ("year", False)),
        "why": "Compact hatchbacks are easier to park and handle in traffic. "
               "I sorted them by lowest kilometres driven, then newest.",
    },
    "family": {
        "label": "Family", "bodies": FAMILY_BODIES, "fuels": (), "owners_max": None,
        "sort": (("year", False), ("km", True)),
        "why": "Seating capacity is not in the data, so I used roomier body styles (SUV and sedan) as a "
               "stand-in. Sorted newest first, then lowest kilometres driven.",
    },
    "highway": {
        "label": "Long drives", "bodies": FAMILY_BODIES, "fuels": ("diesel",), "owners_max": None,
        "sort": (("year", False), ("km", True)),
        "why": "Diesel is commonly chosen for long, high-mileage driving, so I kept diesel SUVs and sedans. "
               "This is a rule of thumb, not a measurement.",
    },
    "first": {
        "label": "First car", "bodies": ("hatchback",), "fuels": (), "owners_max": 1,
        "sort": (("km", True), ("year", False)),
        "why": "Compact hatchbacks with a single previous owner, lowest kilometres first, "
               "are usually the simplest first purchase.",
    },
}
USAGE_PATTERNS = (
    ("family", r"\bfamily\b|\bfamilies\b|\bkids?\b|seven.seater|7.seater"),
    ("highway", r"long.distance|long drives?|highway|road trips?|long trips?"),
    ("city", r"\bcity\b|daily commute|stop.and.go|\btraffic\b"),
    ("first", r"first car|beginner|new driver"),
)

_THIS = re.compile(r"\b(this|selected|my|its)\b|\bit\b")
_NO_CAR_PHRASES = re.compile(r"this car|this vehicle|selected car|my car|overpriced|asking price|its price")
_PRICE_Q = re.compile(
    r"worth|over.?priced|under.?priced|asking price|fair price|good deal|reasonable|is the price|"
    r"price (ok|okay|fair|right)|too expensive|its price"
)
_PROS_Q = re.compile(
    r"\bpros\b|\bcons\b|advantage|disadvantage|strength|weakness|should i buy|worth buying|"
    r"good car|good choice|suitable"
)
_INSPECT_Q = re.compile(r"inspect|check (before|on)|what should i check|checklist")
_MAINT_Q = re.compile(r"maintenance|service|repair|upkeep|running cost|risk")
_TIPS_Q = re.compile(
    r"before (buying|you buy)|\btips\b|checklist|what (should|to) (i )?check|inspection|"
    r"first.time buyer|buying guide|how to buy|safe(ly)? buy"
)
_RESALE_Q = re.compile(r"resale|re-sale|sell my car|selling my car|value of my car|depreciat")
_COMPARE_Q = re.compile(r"compare|versus|\bvs\b|better than|difference between|\bor\b")
_MILEAGE_Q = re.compile(r"mileage|kmpl|km/l|fuel efficien|fuel economy|economical|\befficien")
_RECOMMEND_Q = re.compile(r"show|find|recommend|suggest|list|looking for|i want|i need|best|good|cheap|affordable")


def _norm_series(series):
    return series.astype(str).str.strip().str.casefold()


def _isin_norm(series, values):
    wanted = {str(v).strip().casefold() for v in values}
    return _norm_series(series).isin(wanted)


def _dedupe_contained(values):
    """Drop 'suv' when 'luxury suv' was also matched, and similar overlaps."""
    keep = []
    for value in values:
        low = value.lower()
        if not any(low != other.lower() and re.search(r"(?<![a-z0-9])" + re.escape(low) + r"(?![a-z0-9])", other.lower())
                   for other in values):
            keep.append(value)
    return keep


def _mk(text, table=None, cars=None, actions=None, note=None):
    return {"text": text, "table": table, "cars": cars or [], "actions": actions or [], "note": note}


def _wrap(result):
    """Turn an answer() result into the extended result format."""
    return _mk(str(result.get("text", "")), result.get("table"))


def _num_series(df, col):
    return pd.to_numeric(df[col], errors="coerce") if col and col in df.columns else pd.Series(np.nan, index=df.index)


def _clean(value):
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    return "" if text.lower() in {"nan", "none", "nat", "<na>"} else text


def _title(value, fallback="Not available"):
    text = _clean(value)
    if not text:
        return fallback
    upper = {"bmw": "BMW", "mg": "MG", "cng": "CNG", "lpg": "LPG", "suv": "SUV", "ev": "EV"}
    return " ".join(upper.get(w.lower(), w.capitalize()) for w in text.split())


def _kms(value):
    try:
        return f"{float(value):,.0f} km"
    except (TypeError, ValueError):
        return "Not available"


# ---------------------------------------------------------------------------
# Car finder (used by chat questions AND by the Quick car finder form)
# ---------------------------------------------------------------------------
def find_cars(df, cols, budget=None, fuels=None, trans=None, bodies=None, city=None,
              brands=None, usage=None, prefer_low_risk=False):
    """Filter and rank real dataset records. Returns (pool, applied, notes, why)."""
    price = _col(cols, "price")
    pool = df
    applied, notes = [], []
    if budget is not None and price:
        pool = pool[pool[price] <= budget]
        applied.append(f"price up to {inr(budget)}")

    def apply(key, values, label):
        nonlocal pool
        if not values:
            return
        column = _col(cols, key)
        if not column or column not in pool.columns:
            notes.append(f"The data has no {label} information, so I could not filter by it.")
            return
        pool = pool[_isin_norm(pool[column], values)]
        applied.append(f"{label}: {', '.join(_title(v) for v in values)}")

    apply("fuel", fuels, "fuel")
    apply("transmission", trans, "transmission")
    apply("body", bodies, "body style")
    apply("brand", brands, "brand")
    apply("city", [city] if city else None, "city")

    rule = USAGE_RULES.get(usage) if usage else None
    why = None
    sort = (("year", False), ("km", True))
    if rule:
        trial = pool
        body_col, fuel_col, owner_col = _col(cols, "body"), _col(cols, "fuel"), _col(cols, "owners")
        if rule["bodies"] and not bodies and body_col and body_col in trial.columns:
            trial = trial[_isin_norm(trial[body_col], rule["bodies"])]
        if rule["fuels"] and not fuels and fuel_col and fuel_col in trial.columns:
            trial = trial[_isin_norm(trial[fuel_col], rule["fuels"])]
        if rule["owners_max"] and owner_col and owner_col in trial.columns:
            trial = trial[_num_series(trial, owner_col) <= rule["owners_max"]]
        if trial.empty and not pool.empty:
            notes.append(f"No car fit the usual rule for {rule['label'].lower()} together with your other choices, "
                         "so I relaxed that rule.")
        else:
            pool = trial
            applied.append(f"use: {rule['label']}")
            why = rule["why"]
            sort = rule["sort"]

    ordered = pool
    risk = _col(cols, "risk")
    sort_cols, ascending = [], []
    if prefer_low_risk and risk and risk in ordered.columns:
        rank = {"low": 0, "moderate": 1, "high": 2}
        ordered = ordered.assign(_risk_rank=_norm_series(ordered[risk]).map(rank).fillna(3))
        sort_cols.append("_risk_rank")
        ascending.append(True)
        applied.append("preferring lower maintenance risk")
    for key, asc in sort:
        column = _col(cols, key)
        if column and column in ordered.columns:
            sort_cols.append(column)
            ascending.append(asc)
    if sort_cols:
        ordered = ordered.sort_values(sort_cols, ascending=ascending, na_position="last")
    return ordered, applied, notes, why


def _car_records(pool, cols, limit=MAX_CARDS):
    def get(row, key):
        column = _col(cols, key)
        if not column or column not in row.index:
            return None
        value = row[column]
        return None if _clean(value) == "" else value

    records = []
    for index, row in pool.head(limit).iterrows():
        price, year, km = get(row, "price"), get(row, "year"), get(row, "km")
        records.append({
            "index": int(index) if isinstance(index, (int, np.integer)) else index,
            "name": _clean(get(row, "name")) or _clean(get(row, "brand")),
            "price": None if price is None else float(price),
            "year": None if year is None else int(float(year)),
            "km": None if km is None else float(km),
            "fuel": _clean(get(row, "fuel")),
            "trans": _clean(get(row, "transmission")),
            "city": _clean(get(row, "city")),
            "body": _clean(get(row, "body")),
            "risk": _clean(get(row, "risk")).title(),
        })
    return records


def _summary_table(pool, cols, rows=8):
    wanted = [("name", "Vehicle"), ("brand", "Brand"), ("year", "Year"), ("fuel", "Fuel"),
              ("transmission", "Transmission"), ("km", "Odometer (km)"), ("price", "Price (INR)")]
    pick = {cols[k]: label for k, label in wanted if _col(cols, k) and cols[k] in pool.columns}
    return pool[list(pick)].head(rows).rename(columns=pick)


def finder_result(df, cols, **filters):
    pool, applied, notes, why = find_cars(df, cols, **filters)
    price = _col(cols, "price")
    if pool.empty:
        lowest = f" The lowest listed price in the dataset is {inr(df[price].min())}." if price else ""
        return _mk(
            f"No vehicles in the dataset match: {'; '.join(applied) or 'your choices'}.{lowest} "
            "Try a higher budget or fewer conditions.",
            note=" ".join(notes) or None,
            actions=[{"label": "Browse all used cars", "kind": "browse", "payload": {}}],
        )
    shown = min(MAX_CARDS, len(pool))
    text = f"**{len(pool):,}** vehicles in the dataset match ({'; '.join(applied) or 'no filters'}). "
    text += f"Here are the top {shown}. "
    text += (why + " ") if why else "They are sorted newest first, then lowest odometer. "
    text += "These are historical records, not live listings."
    if filters.get("prefer_low_risk") and not _col(cols, "risk"):
        notes.append("Maintenance-risk labels could not be matched to these cars, so that preference was not applied.")
    return _mk(
        text, table=_summary_table(pool, cols), cars=_car_records(pool, cols),
        note=" ".join(notes) or None,
        actions=[{"label": "Open Browse Used Cars", "kind": "browse", "payload": {}}],
    )


# ---------------------------------------------------------------------------
# Selected-car handlers (ctx comes from the page; nothing here is invented)
# ---------------------------------------------------------------------------
def _peer_group(df, cols, ctx):
    price, year, km = _col(cols, "price"), _col(cols, "year"), _col(cols, "km")
    fuel = _col(cols, "fuel")
    if not price:
        return df.head(0)
    pool = df[df[price] > 0]
    if ctx.get("index") in pool.index:
        pool = pool.drop(index=ctx["index"])
    group = pool
    if fuel and ctx.get("fuel"):
        same = group[_norm_series(group[fuel]) == ctx["fuel"].strip().casefold()]
        if not same.empty:
            group = same
    if year and ctx.get("year") is not None and not group.empty:
        years = _num_series(group, year)
        close = group[(years - ctx["year"]).abs() <= 2]
        if len(close) >= 5:
            group = close
        else:
            wide = group[(years - ctx["year"]).abs() <= 4]
            if len(wide) >= 5:
                group = wide
    if km and ctx.get("km") is not None and not group.empty:
        kms = _num_series(group, km)
        near = group[kms.isna() | kms.between(max(0, ctx["km"] * 0.5), ctx["km"] * 1.5)]
        if len(near) >= 5:
            group = near
    return group


def _ctx_title(ctx):
    bits = [_title(ctx.get("name"), "Selected car")]
    if ctx.get("year"):
        bits.insert(0, str(ctx["year"]))
    return " ".join(bits)


def _ctx_price(df, cols, ctx):
    listed, estimate = ctx.get("price"), ctx.get("estimate")
    actions = [{"label": "Check fair price in Price Intelligence", "kind": "price", "payload": {}},
               {"label": "Explore Maintenance & Resale", "kind": "care", "payload": {}}]
    if not listed:
        return _mk(f"I do not have a listed price for the {_ctx_title(ctx)}, so I cannot judge whether it is fair.",
                   actions=actions)
    peers = _peer_group(df, cols, ctx)
    price = _col(cols, "price")
    rows = [{"Measure": "Listed price", "Value": inr(listed)}]
    if estimate:
        rows.append({"Measure": "AI estimated market value", "Value": inr(estimate)})
    median = low = high = None
    if len(peers) >= MIN_GROUP:
        median = float(peers[price].median())
        low, high = float(peers[price].quantile(0.25)), float(peers[price].quantile(0.75))
        rows.append({"Measure": f"Similar cars, typical price ({len(peers):,} cars)", "Value": inr(median)})
        rows.append({"Measure": "Similar cars, middle half", "Value": f"{inr(low)} to {inr(high)}"})

    if estimate:
        pct = (listed - estimate) / estimate * 100
        if pct > 3:
            verdict = (f"The listed price is about {abs(pct):.1f}% **above** the AI estimate, so there may be room to negotiate.")
        elif pct < -3:
            verdict = (f"The listed price is about {abs(pct):.1f}% **below** the AI estimate. That can be a good sign, "
                       "but check the condition and paperwork carefully, because unusually low prices deserve a closer look.")
        else:
            verdict = "The listed price is **very close** to the AI estimate."
        basis = "the existing price model's estimate"
    elif median:
        pct = (listed - median) / median * 100
        if abs(pct) < 5:
            verdict = "The listed price is **close to** the typical price of similar cars."
        else:
            verdict = f"The listed price is about {abs(pct):.0f}% **{'above' if pct > 0 else 'below'}** the typical price of similar cars."
        basis = "similar cars in the dataset (the AI estimate was not available for this car)"
    else:
        return _mk(f"I found too few similar cars to judge the price of the {_ctx_title(ctx)}.",
                   table=pd.DataFrame(rows), actions=actions)
    return _mk(
        f"For the **{_ctx_title(ctx)}**: {verdict} This comparison is based on {basis}.",
        table=pd.DataFrame(rows), actions=actions,
        note="An estimate is a starting point, not a guaranteed offer. Condition, service history and location change real prices.",
    )


def _ctx_proscons(df, cols, ctx):
    peers = _peer_group(df, cols, ctx)
    year, km, owners, price = _col(cols, "year"), _col(cols, "km"), _col(cols, "owners"), _col(cols, "price")
    pros, cons = [], []
    if len(peers) >= MIN_GROUP:
        if ctx.get("year") is not None and year:
            newer = float((_num_series(peers, year) < ctx["year"]).mean() * 100)
            if newer >= 60:
                pros.append(f"Manufactured {ctx['year']}, newer than {newer:.0f}% of similar cars.")
            elif newer <= 40:
                cons.append(f"Manufactured {ctx['year']}, older than {100 - newer:.0f}% of similar cars.")
        if ctx.get("km") is not None and km:
            less = float((_num_series(peers, km) > ctx["km"]).mean() * 100)
            if less >= 60:
                pros.append(f"Driven {_kms(ctx['km'])}, less than {less:.0f}% of similar cars.")
            elif less <= 40:
                cons.append(f"Driven {_kms(ctx['km'])}, more than {100 - less:.0f}% of similar cars.")
        if ctx.get("price") and price:
            median = float(peers[price].median())
            pct = (ctx["price"] - median) / median * 100
            if pct <= -10:
                pros.append(f"Listed about {abs(pct):.0f}% below the typical price of similar cars (check why).")
            elif pct >= 10:
                cons.append(f"Listed about {pct:.0f}% above the typical price of similar cars.")
    if ctx.get("owners") is not None:
        if ctx["owners"] <= 1:
            pros.append("Single previous owner.")
        elif ctx["owners"] >= 3:
            cons.append(f"{int(ctx['owners'])} previous owners, so ask for the full ownership history.")
    risk = (ctx.get("risk") or "").lower()
    if risk == "low":
        pros.append("Recorded maintenance risk is **Low**.")
    elif risk == "high":
        cons.append("Recorded maintenance risk is **High**, so get a mechanic's inspection.")
    elif risk == "moderate":
        cons.append("Recorded maintenance risk is **Moderate**, so check the service history.")
    fit = (ctx.get("fitness") or "").lower()
    if fit == "true":
        pros.append("A fitness certificate is recorded in the listing (check it is valid).")
    elif fit == "false":
        cons.append("No fitness certificate is recorded in the listing.")

    if not pros and not cons:
        return _mk(f"I do not have enough comparable data to list strengths and weaknesses for the {_ctx_title(ctx)}.",
                   actions=[{"label": "Explore Maintenance & Resale", "kind": "care", "payload": {}}])
    text = f"Here is what the listing data says about the **{_ctx_title(ctx)}**.\n\n"
    text += "**Strengths**\n" + ("\n".join(f"- {p}" for p in pros) if pros else "- Nothing stands out in the data.") + "\n\n"
    text += "**Things to watch**\n" + ("\n".join(f"- {c}" for c in cons) if cons else "- Nothing stands out in the data.")
    return _mk(
        text,
        actions=[{"label": "Is the price fair?", "kind": "ask", "payload": {"q": "Is this car worth its asking price?"}},
                 {"label": "Explore Maintenance & Resale", "kind": "care", "payload": {}}],
        note="This comes from listing data, not a physical inspection. Always inspect the car before you decide.",
    )


GENERAL_CHECKS = [
    "**Engine and drive:** cold start, smoke, leaks, unusual noise, smooth gears and clutch.",
    "**Brakes and tyres:** smooth stopping without pulling, even tyre tread.",
    "**Battery and electricals:** reliable start, lights, belts and warning indicators.",
    "**Suspension and steering:** no knocking or vibration on a test drive.",
    "**Service history:** records that match the odometer, and accident or flood history.",
    "**Paperwork:** registration, insurance, ownership transfer and any pending challans or loans.",
    "**Fitness certificate:** valid where applicable.",
]


def _ctx_inspect(df, cols, ctx):
    priority = []
    age = None if ctx.get("year") is None else CURRENT_YEAR - ctx["year"]
    km, fuel = ctx.get("km"), (ctx.get("fuel") or "").lower()
    if age is not None and age >= 8:
        priority.append(f"At {age} years old, look closely at the engine, cooling system, suspension and rubber parts.")
    if km is not None and km >= 100000:
        priority.append(f"At {_kms(km)}, ask for service records and check the clutch or gearbox, brakes and tyres.")
    elif km is not None and km >= 50000:
        priority.append(f"At {_kms(km)}, check which services are due and the wear on brakes and tyres.")
    if "cng" in fuel or "lpg" in fuel:
        priority.append("Ask for the gas-kit fitment papers and the cylinder test certificate.")
    if ctx.get("owners") is not None and ctx["owners"] >= 2:
        priority.append("Ask why it is being sold and confirm the ownership transfer papers.")
    if (ctx.get("fitness") or "").lower() == "false":
        priority.append("No fitness certificate is recorded, so ask the seller about its status first.")
    text = f"Before buying the **{_ctx_title(ctx)}**:\n\n"
    if priority:
        text += "**Priority checks for this car**\n" + "\n".join(f"- {p}" for p in priority) + "\n\n"
    text += "**Standard checks**\n" + "\n".join(f"- {c}" for c in GENERAL_CHECKS)
    return _mk(
        text,
        actions=[{"label": "Open the 7-point checklist", "kind": "care", "payload": {}}],
        note="This is general inspection advice, not a diagnosis. It does not mean a fault has been found.",
    )


def _ctx_maintenance(df, cols, ctx):
    age = None if ctx.get("year") is None else CURRENT_YEAR - ctx["year"]
    risk = ctx.get("risk")
    bits = []
    if risk:
        bits.append(f"The recorded maintenance-risk category for the **{_ctx_title(ctx)}** is **{risk}**.")
    else:
        bits.append(f"I could not confirm a recorded maintenance-risk category for the {_ctx_title(ctx)}.")
    factors = []
    if age is not None:
        factors.append(f"age {age} years ({'10 or more, flagged' if age >= 10 else 'under 10'})")
    if ctx.get("km") is not None:
        factors.append(f"{_kms(ctx['km'])} driven ({'100,000 km or more, flagged' if ctx['km'] >= 100000 else 'under 100,000 km'})")
    fit = (ctx.get("fitness") or "").lower()
    if fit:
        factors.append("fitness certificate " + {"true": "on record", "false": "not on record, flagged"}.get(fit, "not confirmed"))
    if factors:
        bits.append("The categories are built from age, kilometres driven and the fitness certificate. For this car: "
                    + "; ".join(factors) + ".")
    bits.append("I do not have repair-cost figures, so I cannot estimate what maintenance would cost. "
                "The Maintenance & Resale page runs the full AI check and a 7-point checklist.")
    return _mk(
        "\n\n".join(bits),
        actions=[{"label": "Explore Maintenance & Resale", "kind": "care", "payload": {}}],
        note="A category describes a statistical group of cars. It is not a mechanical diagnosis.",
    )


def _no_car_selected():
    return _mk(
        "I can answer that for a specific car, but none is selected yet. Open a car from **Browse Used Cars** "
        "(or pick one from the finder results here) and ask again.",
        actions=[{"label": "Browse Used Cars", "kind": "browse", "payload": {}}],
    )


# ---------------------------------------------------------------------------
# General guidance handlers
# ---------------------------------------------------------------------------
def _tips_buying():
    text = (
        "**Before you buy a used car**\n\n"
        + "\n".join(f"- {c}" for c in GENERAL_CHECKS)
        + "\n\n**Smart buying habits**\n"
        "- Take a test drive of at least 20 to 30 minutes, including some traffic and some open road.\n"
        "- Have an independent mechanic inspect it, and do not rely only on the seller's word.\n"
        "- Compare the price with similar cars before you negotiate.\n"
        "- Pay through traceable channels and complete the ownership transfer properly.\n"
        "- If this is your first car, a single-owner compact hatchback with low kilometres is usually the simplest start."
    )
    return _mk(
        text,
        actions=[{"label": "Open the 7-point checklist", "kind": "care", "payload": {}},
                 {"label": "Find a first car", "kind": "ask", "payload": {"q": "Recommend a first car"}}],
        note="General guidance, not taken from the dataset.",
    )


def _resale_info(df, cols, ctx):
    price, year, fuel = _col(cols, "price"), _col(cols, "year"), _col(cols, "fuel")
    table, text = None, ("To estimate resale value, compare your car with similar ones of the same fuel type, age and "
                         "kilometres driven. The Price Intelligence page runs the trained model, and the Maintenance & "
                         "Resale page shows similar cars and how prices change with age.")
    if price and year:
        pool = df
        if ctx and ctx.get("fuel") and fuel:
            same = pool[_norm_series(pool[fuel]) == ctx["fuel"].strip().casefold()]
            if len(same) >= 60:
                pool = same
        ages = (CURRENT_YEAR - _num_series(pool, year)).round()
        grouped = pool.assign(_age=ages).groupby("_age")[price].agg(median="median", count="size").reset_index()
        grouped = grouped[(grouped["count"] >= 20) & grouped["_age"].between(3, 20)].head(10)
        if len(grouped) >= 3:
            table = pd.DataFrame({"Car age (years)": grouped["_age"].astype(int),
                                  "Typical listed price (INR)": grouped["median"].round(0).astype(int),
                                  "Cars": grouped["count"].astype(int)})
            text += " The table shows typical listed prices by age in this dataset."
    actions = [{"label": "Check fair price", "kind": "price", "payload": {}},
               {"label": "Explore Maintenance & Resale", "kind": "care", "payload": {}}]
    return _mk(text, table=table, actions=actions,
               note="Typical prices summarise listed cars. They are a market pattern, not a forecast or a guaranteed offer.")


def _compare_models(q, df, cols):
    price, year, km, fuel = (_col(cols, k) for k in ("price", "year", "km", "fuel"))
    risk = _col(cols, "risk")
    for key in ("model", "name", "brand"):
        column = _col(cols, key)
        if not column or column not in df.columns:
            continue
        hits = _dedupe_contained(_find_values(q, df[column]))
        if len(hits) >= 2:
            break
    else:
        return None
    hits = hits[:3]
    rows, picks = [], []
    for hit in hits:
        sub = df[_norm_series(df[column]) == hit.strip().casefold()]
        if len(sub) < 1:
            continue
        row = {"Car": _title(hit), "Listings": len(sub), "Median price (INR)": int(sub[price].median())}
        if year:
            row["Median year"] = int(_num_series(sub, year).median())
        if km:
            row["Median km driven"] = int(_num_series(sub, km).median())
        if fuel:
            mode = sub[fuel].mode()
            row["Most common fuel"] = _title(mode.iloc[0]) if len(mode) else "Not available"
        if risk and sub[risk].notna().any():
            row["Low risk share (%)"] = round((_norm_series(sub[risk]) == "low").mean() * 100, 1)
        rows.append(row)
        nearest = (sub[price] - sub[price].median()).abs().idxmin()
        picks.append(int(nearest))
    if len(rows) < 2:
        return None
    cheaper = min(rows, key=lambda r: r["Median price (INR)"])
    small = [r["Car"] for r in rows if r["Listings"] < MIN_GROUP]
    text = (f"Here is how **{' vs '.join(r['Car'] for r in rows)}** compare in the dataset. By median listed price, "
            f"**{cheaper['Car']}** is lowest at {inr(cheaper['Median price (INR)'])}. This compares groups of listings, "
            "not individual cars, so condition and age still matter.")
    if small:
        text += f" ({', '.join(small)} has fewer than {MIN_GROUP} listings, so treat it with caution.)"
    return _mk(
        text, table=pd.DataFrame(rows),
        actions=[{"label": "Open Compare Cars with one listing of each", "kind": "compare", "payload": {"picks": picks}}],
        note="The Compare Cars page opens with the listing closest to each model's median price.",
    )


FUEL_GUIDANCE = (
    "**How to choose (general guidance, not from the dataset)**\n"
    "- **Petrol:** usually cheaper to buy and service. A good fit for city and moderate use.\n"
    "- **Diesel:** often chosen for high yearly driving and highways. Engines can cost more to service, and very short "
    "city trips can be hard on newer diesel emission systems.\n"
    "- **CNG:** low running cost per km where CNG stations are easy to reach. The cylinder takes boot space, and you "
    "should check the kit papers and cylinder test certificate.\n"
    "- **Electric:** low running cost. Check battery health, charging access and the battery warranty."
)


def _fuel_choice(q, df, cols):
    price, km, year, fuel = (_col(cols, k) for k in ("price", "km", "year", "fuel"))
    risk = _col(cols, "risk")
    if not (price and fuel):
        return None
    found = _dedupe_contained(_find_values(q, df[fuel]))
    if len(found) < 2:
        counts = df[fuel].astype(str).value_counts()
        found = [v for v in counts.index if counts[v] >= MIN_GROUP][:4]
    rows = []
    for value in found[:4]:
        sub = df[_norm_series(df[fuel]) == value.strip().casefold()]
        row = {"Fuel type": _title(value), "Listings": len(sub), "Median price (INR)": int(sub[price].median())}
        if km:
            row["Median km driven"] = int(_num_series(sub, km).median())
        if year:
            row["Median age (years)"] = int(CURRENT_YEAR - _num_series(sub, year).median())
        if risk and sub[risk].notna().any():
            row["High risk share (%)"] = round((_norm_series(sub[risk]) == "high").mean() * 100, 1)
        rows.append(row)
    if len(rows) < 2:
        return None
    table = pd.DataFrame(rows)
    text = ("Here is how fuel types compare in the dataset. These are group medians across all listings, so they "
            "mix different car models and ages.\n\n" + FUEL_GUIDANCE)
    return _mk(text, table=table,
               actions=[{"label": "Find cars by fuel type", "kind": "ask", "payload": {"q": "Show diesel cars under 10 lakh"}}],
               note="Group figures describe the dataset. They are not a promise about any single car.")


def _mileage_note(df, cols, ev, ecols):
    text = ("The dataset records the **odometer reading** (kilometres already driven) but **not fuel economy** "
            "(km per litre), so I cannot rank cars by mileage. "
            "For fuel economy, check the manufacturer's figure for the model and ask the seller about real-world "
            "consumption during the test drive.")
    table = None
    energy, name = _col(ecols, "energy"), _col(ecols, "name")
    if ev is not None and energy and energy in ev.columns:
        e = ev.copy()
        e[energy] = pd.to_numeric(e[energy], errors="coerce")
        e = e.dropna(subset=[energy]).sort_values(energy).head(5)
        if len(e):
            pick = {energy: "Energy use (kWh/km)"}
            if name and name in e.columns:
                pick = {name: "Electric vehicle", **pick}
            table = e[list(pick)].rename(columns=pick)
            text += " I do have efficiency data for electric vehicles, so here are the five most efficient (lowest kWh per km)."
    return _mk(text, table=table,
               actions=[{"label": "Browse Used Cars", "kind": "browse", "payload": {}}])


# ---------------------------------------------------------------------------
# Router
# ---------------------------------------------------------------------------
def advise(question, used, ucols, ev=None, ecols=None, ctx=None):
    """
    Return {"text", "table", "cars", "actions", "note"}.
    Questions about a selected car use `ctx`; everything else is routed to the
    data handlers, with the original answer() as the final fallback.
    """
    q = (question or "").lower().strip()
    if not q:
        return _mk(HELP_TEXT)
    if used is None or not _col(ucols, "price"):
        return _wrap(answer(question, used, ucols, ev, ecols))

    df = _prepare(used, ucols)
    if df.empty:
        return _wrap(answer(question, used, ucols, ev, ecols))

    budget, budget_error = parse_budget(q)
    if budget_error:
        return _mk(budget_error)

    # ---- questions about the selected car ----
    refers = bool(_THIS.search(q)) or bool(_NO_CAR_PHRASES.search(q))
    car_intent = None
    if _INSPECT_Q.search(q):
        car_intent = "inspect"
    elif _PRICE_Q.search(q):
        car_intent = "price"
    elif _PROS_Q.search(q):
        car_intent = "pros"
    elif _MAINT_Q.search(q):
        car_intent = "maintenance"
    if car_intent and refers:
        if ctx:
            handler = {"inspect": _ctx_inspect, "price": _ctx_price,
                       "pros": _ctx_proscons, "maintenance": _ctx_maintenance}[car_intent]
            return handler(df, ucols, ctx)
        if _NO_CAR_PHRASES.search(q):
            return _no_car_selected()

    if _TIPS_Q.search(q):
        return _tips_buying()
    if _RESALE_Q.search(q):
        return _resale_info(df, ucols, ctx)

    if _COMPARE_Q.search(q):
        result = _compare_models(q, df, ucols)
        if result:
            return result
        fuel_names = _find_values(q, df[_col(ucols, "fuel")]) if _col(ucols, "fuel") else []
        if re.search(r"compare|versus|\bvs\b", q) and not fuel_names:
            return _mk(
                "Tell me two models and I will compare them from the data, for example **\"Compare swift and i20\"**. "
                "Or open the Compare Cars page to put listings side by side.",
                actions=[{"label": "Open Compare Cars", "kind": "compare", "payload": {"picks": []}}],
            )

    fuel_col = _col(ucols, "fuel")
    if fuel_col and (re.search(r"petrol (vs|or|versus)|diesel (vs|or|versus)|cng (vs|or)|which fuel|fuel type (should|is best)|"
                               r"should i (buy|get|choose) (a )?(petrol|diesel|cng|electric)", q)
                     or len(_dedupe_contained(_find_values(q, df[fuel_col]))) >= 2 and re.search(r"\bvs\b|versus|\bor\b|better|compare", q)):
        result = _fuel_choice(q, df, ucols)
        if result:
            return result

    if _MILEAGE_Q.search(q):
        return _mileage_note(df, ucols, ev, ecols)

    # ---- finder: usage / budget / filter words ----
    usage = next((key for key, pattern in USAGE_PATTERNS if re.search(pattern, q)), None)
    filters = {}
    for key, param in (("fuel", "fuels"), ("transmission", "trans"), ("body", "bodies"), ("brand", "brands")):
        column = _col(ucols, key)
        if column and column in df.columns:
            hits = _dedupe_contained(_find_values(q, df[column]))
            if hits and not (key == "body" and hits == ["Unknown"]):
                filters[param] = hits
    city_col = _col(ucols, "city")
    if city_col and city_col in df.columns:
        cities = _dedupe_contained(_find_values(q, df[city_col]))
        if cities:
            filters["city"] = cities[0]
    wants_list = bool(_RECOMMEND_Q.search(q))
    if budget is not None or usage or (filters and wants_list and not re.search(r"median|average|price of", q)):
        return finder_result(df, ucols, budget=budget, usage=usage, **filters)

    return _wrap(answer(question, used, ucols, ev, ecols))


# ===========================================================================
# Streamlit chatbot interface
# Helpers kept from the original page (used as a fallback data loader)
# ===========================================================================

def _find_project_root():
    """Find the AI-AutoInsight project root from the current working directory."""
    from pathlib import Path

    here = Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / "data").exists() or (candidate / "app.py").exists():
            return candidate
    return here


def _load_csv(root, candidates, search_patterns=()):
    """Load the first available CSV from known project-relative locations."""
    from pathlib import Path

    for relative in candidates:
        path = root / relative
        if path.is_file():
            try:
                return pd.read_csv(path), path
            except Exception:
                continue

    # Fallback: search within the project for a matching filename.
    for pattern in search_patterns:
        try:
            matches = list(root.rglob(pattern))
        except Exception:
            matches = []
        for path in matches:
            if path.is_file():
                try:
                    return pd.read_csv(path), path
                except Exception:
                    continue
    return None, None


def _normalise_name(value):
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def _map_columns(df, aliases):
    """Map chatbot concepts to real columns, tolerating common naming styles."""
    if df is None:
        return {}
    normalised = {_normalise_name(c): c for c in df.columns}
    mapping = {}
    for concept, names in aliases.items():
        for name in names:
            key = _normalise_name(name)
            if key in normalised:
                mapping[concept] = normalised[key]
                break
        if concept not in mapping:
            # Allow a partial-name match for variations such as "ARAI Range (km)".
            for name in names:
                key = _normalise_name(name)
                if len(key) >= 4:
                    match = next((col for norm, col in normalised.items()
                                  if key in norm or norm in key), None)
                    if match is not None:
                        mapping[concept] = match
                        break
    return mapping




# ===========================================================================
# STREAMLIT INTERFACE  (AI-AutoInsight design system)
# ===========================================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = PROJECT_ROOT / "models"
ENGINEERED_PATH = PROJECT_ROOT / "data" / "cleaned" / "used_cars_feature_engineered.csv"
PRICE_MODEL_PATH = MODEL_DIR / "gradient_boosting_price_model.pkl"
PRICE_FEATURES_PATH = MODEL_DIR / "price_model_features.pkl"

PAGE_TARGETS = {
    "browse": ["pages/discover_cars.py", "pages/browse_cars.py"],
    "price": ["pages/price_prediction.py", "pages/predict_price.py"],
    "compare": ["pages/comparison.py"],
    "care": ["pages/maintenance.py", "pages/car_care.py"],
}
PAGE_NAMES = {"browse": "Browse Used Cars", "price": "Price Intelligence",
              "compare": "Compare Cars", "care": "Maintenance & Resale"}
MAX_COMPARE_CARS = 4
MAX_QUESTION_CHARS = 400

USED_ALIASES = {
    "price": ["sale_price", "price", "selling_price", "listed_price", "price_inr"],
    "name": ["car_name", "vehicle_name", "name", "model_name"],
    "brand": ["make", "brand", "manufacturer", "car_brand"],
    "year": ["yr_mfr", "manufacturing_year", "year", "model_year"],
    "fuel": ["fuel_type", "fuel", "fueltype"],
    "transmission": ["transmission", "transmission_type", "gearbox"],
    "km": ["kms_run", "km_driven", "kilometers_driven", "odometer", "mileage_km"],
    "risk": ["maintenance_risk", "maintenance_risk_category", "risk_category", "risk_label", "risk_level", "risk"],
    "body": ["body_type", "body_style"],
    "city": ["city", "registered_city"],
    "owners": ["total_owners", "owner_count", "number_of_owners"],
    "model": ["model", "car_model"],
    "fitness": ["fitness_certificate"],
}
EV_ALIASES = {
    "battery": ["battery_kwh", "battery_capacity_kwh", "battery_capacity", "battery"],
    "range": ["arai_range_km", "real_range_km", "range_km", "driving_range", "range"],
    "motor": ["motor_power_kw", "motor_power", "power_kw", "motor"],
    "energy": ["energy_consumption_kwh_per_km", "energy_consumption", "consumption_kwh_km"],
    "price": ["price_lakh_inr", "price_lakh", "price"],
    "name": ["car_name", "vehicle_name", "model", "name"],
}

ADVISOR_CSS = """
<style>
/* ---------- Hero (matches the approved screenshot) ---------- */
.st-key-adv_hero {
    position: relative; overflow: hidden;
    border: 1px solid #D5E3DC; border-radius: 26px;
    padding: 30px 8px 26px 38px !important;
    background:
        radial-gradient(circle at 74% 20%, rgba(255,255,255,.75), transparent 34%),
        radial-gradient(circle at 96% 70%, rgba(8,122,101,.22), transparent 46%),
        linear-gradient(100deg, #FBFBF7 0%, #F1F5F0 44%, #D9EAE3 78%, #BFDCD2 100%);
    box-shadow: 0 14px 36px rgba(6,78,67,.12);
    margin-bottom: 14px;
}
.adv-title {
    font-family: 'Manrope','DM Sans',sans-serif; font-weight: 800; color: #10231F;
    font-size: clamp(2rem, 3.6vw, 3.1rem); letter-spacing: -.02em; line-height: 1.05; margin: 0;
}
.adv-sub { color: #24403A; font-weight: 600; font-size: clamp(1rem, 1.5vw, 1.35rem); margin: 10px 0 20px 0; }
.adv-art { width: 100%; height: auto; display: block; }

/* the big input card from the screenshot */
.st-key-adv_hero [data-testid="stForm"] {
    background: #FFFFFF; border: 1px solid #E2ECE6; border-radius: 22px;
    padding: 14px 16px; box-shadow: 0 10px 26px rgba(6,78,67,.12);
}
.st-key-adv_hero [data-testid="stForm"] input {
    background: #FFFFFF !important; border: none !important; box-shadow: none !important;
    font-size: 1.12rem !important; color: #202824 !important; padding: 14px 6px !important;
}
.st-key-adv_hero [data-testid="stForm"] [data-baseweb="input"],
.st-key-adv_hero [data-testid="stForm"] [data-baseweb="base-input"] {
    background: #FFFFFF !important; border: none !important; box-shadow: none !important;
}
.st-key-adv_hero [data-testid="stFormSubmitButton"] button {
    width: 56px; height: 56px; min-height: 56px; border-radius: 50% !important; padding: 0 !important;
    background: #064E43 !important; color: #FFFFFF !important; border: 2px solid #064E43 !important;
    font-size: 1.5rem !important; font-weight: 800 !important; box-shadow: 0 6px 16px rgba(6,78,67,.32);
}
.st-key-adv_hero [data-testid="stFormSubmitButton"] button:hover { background: #073B37 !important; }

/* ---------- Suggestion chips ---------- */
.adv-eyebrow { font-size: 11px; font-weight: 800; letter-spacing: 1.6px; color: #087A65; text-transform: uppercase; margin: 6px 0 8px 2px; }
.st-key-adv_chips [data-testid="stBaseButton-secondary"] {
    background: #FFFFFF !important; color: #064E43 !important; border: 1.5px solid #CFE0D8 !important;
    border-radius: 999px !important; font-weight: 700 !important; font-size: .88rem !important;
    padding: 4px 14px !important; min-height: 40px; white-space: normal;
}
.st-key-adv_chips [data-testid="stBaseButton-secondary"]:hover { border-color: #064E43 !important; background: #EAF3EE !important; }

/* ---------- Panels ---------- */
.adv-panel { background: #FFFFFF; border: 1px solid #E2E9E1; border-radius: 20px; padding: 18px 20px;
    box-shadow: 0 6px 18px rgba(6,78,67,.07); color: #202824; margin-bottom: 12px; }
.adv-panel h4 { margin: 0 0 4px 0; font-size: 1.05rem; color: #10231F; font-family: 'Manrope','DM Sans',sans-serif; }
.adv-muted { color: #5F716A; font-size: .86rem; }
.adv-chip { display: inline-block; background: #EAF3EE; color: #064E43; border-radius: 999px; padding: 4px 11px;
    font-size: .78rem; font-weight: 700; margin: 6px 6px 0 0; }
.adv-chip.gold { background: #F7EFDC; color: #7A5C1B; }
.adv-role { display: flex; align-items: center; gap: 10px; background: #F3F5F2; border: 1px solid #E2E9E1;
    border-radius: 14px; padding: 10px 14px; color: #43584F; font-size: .88rem; }
.adv-role b { color: #064E43; }

.st-key-adv_ctx_actions [data-testid="stBaseButton-primary"],
.st-key-adv_finder [data-testid="stBaseButton-primary"],
.st-key-adv_finder [data-testid="stFormSubmitButton"] button {
    background: #064E43 !important; color: #FFFFFF !important; border: 1.5px solid #064E43 !important;
    border-radius: 12px !important; font-weight: 800 !important;
}
.st-key-adv_ctx_actions [data-testid="stBaseButton-secondary"], .st-key-adv_chat_tools [data-testid="stBaseButton-secondary"] {
    background: #FFFFFF !important; color: #064E43 !important; border: 1.5px solid #064E43 !important;
    border-radius: 12px !important; font-weight: 700 !important;
}

/* ---------- Chat ---------- */

/* ---------- Chat messages: AI + User ---------- */
[data-testid="stChatMessage"] {
    background: #FFFFFF !important;
    border: 1px solid #E2E9E1 !important;
    border-radius: 18px;
    padding: 14px 18px;
    box-shadow: 0 4px 14px rgba(6,78,67,.06);
    color: #202824 !important;
}

/* AI message text */
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) p,
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) li,
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) span,
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) strong,
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) h1,
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) h2,
[data-testid="stChatMessage"]:not(:has([data-testid="stChatMessageAvatarUser"])) h3 {
    color: #202824 !important;
}

/* User message bubble */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    background: #064E43 !important;
    border-color: #064E43 !important;
    flex-direction: row-reverse;
    margin-left: 16%;
}

/* User message text */
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) p,
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) li,
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) span,
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) strong,
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) h1,
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) h2,
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) h3 {
    color: #FFFFFF !important;
}

/* Markdown content inside both messages */
[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] {
    color: inherit !important;
}

[data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p {
    opacity: 1 !important;
}


/* ---------- Recommendation cards ---------- */
.adv-card { background: #FFFFFF; border: 1px solid #E2E9E1; border-radius: 16px; overflow: hidden;
    box-shadow: 0 4px 14px rgba(6,78,67,.07); color: #202824; }
.adv-card-img { height: 112px; background: #EEF3EC; display: flex; align-items: center; justify-content: center; overflow: hidden; }
.adv-card-img img, .adv-card-img .nd-car-image { width: 100%; height: 100%; object-fit: cover; }
.adv-card-body { padding: 12px 14px 10px 14px; }
.adv-card-name { font-weight: 800; font-size: .98rem; line-height: 1.2; }
.adv-card-price { font-weight: 800; color: #064E43; font-size: 1.15rem; margin: 5px 0 3px 0; }
.adv-card-meta { font-size: .8rem; color: #5F716A; }
.st-key-adv_chat [data-testid="stBaseButton-secondary"] {
    border-radius: 11px !important; font-weight: 700 !important; color: #064E43 !important; border: 1.5px solid #064E43 !important; background: #FFFFFF !important;
}
.st-key-adv_chat [data-testid="stBaseButton-primary"] {
    border-radius: 11px !important; font-weight: 800 !important; background: #064E43 !important; border: 1.5px solid #064E43 !important; color: #FFFFFF !important;
}
</style>
"""

ROBOT_HERO_SVG = " ".join(line.strip() for line in """
<svg class="adv-art" viewBox="0 0 600 360" xmlns="http://www.w3.org/2000/svg" role="img"
 aria-label="Friendly assistant robot waving next to a car">
<defs>
<linearGradient id="advCar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2F6F66"/><stop offset="1" stop-color="#0C3A35"/></linearGradient>
<linearGradient id="advBody" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#DCE8E3"/></linearGradient>
<radialGradient id="advEye" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#E9FFFD"/><stop offset=".55" stop-color="#43D6CF"/><stop offset="1" stop-color="#14A39B"/></radialGradient>
</defs>
<ellipse cx="330" cy="334" rx="250" ry="12" fill="#064E43" opacity=".16"/>
<path d="M300 300 L300 262 Q302 232 334 224 L402 210 Q430 168 478 166 L552 166 Q584 168 604 190 L640 214 L640 300 Z"
 fill="url(#advCar)"/>
<path d="M418 212 Q438 182 480 180 L548 180 Q574 182 590 202 Z" fill="#9FC3BA" opacity=".85"/>
<path d="M300 262 L640 262" stroke="#D9BC82" stroke-width="2" opacity=".8"/>
<path d="M334 250 L356 244 L356 256 L334 262 Z" fill="#E7F2EF" opacity=".9"/>
<circle cx="410" cy="300" r="34" fill="#102623"/><circle cx="410" cy="300" r="20" fill="#C5D4CF"/><circle cx="410" cy="300" r="6" fill="#4F6760"/>
<circle cx="568" cy="300" r="34" fill="#102623"/><circle cx="568" cy="300" r="20" fill="#C5D4CF"/><circle cx="568" cy="300" r="6" fill="#4F6760"/>
<path d="M120 296 Q116 262 150 252 L250 252 Q286 262 282 296 L270 322 L132 322 Z" fill="url(#advBody)" stroke="#CBDAD4" stroke-width="2"/>
<rect x="168" y="30" width="116" height="104" rx="40" fill="url(#advBody)" stroke="#CBDAD4" stroke-width="2"/>
<rect x="156" y="62" width="20" height="44" rx="10" fill="#B9E8E2"/><rect x="276" y="62" width="20" height="44" rx="10" fill="#B9E8E2"/>
<path d="M170 58 Q226 4 282 58" fill="none" stroke="#B9E8E2" stroke-width="7" stroke-linecap="round"/>
<rect x="180" y="50" width="92" height="64" rx="26" fill="#10201D"/>
<circle cx="208" cy="80" r="12" fill="url(#advEye)"/><circle cx="244" cy="80" r="12" fill="url(#advEye)"/>
<path d="M214 100 Q226 108 238 100" fill="none" stroke="#43D6CF" stroke-width="4" stroke-linecap="round"/>
<rect x="214" y="132" width="24" height="14" rx="5" fill="#10201D"/>
<rect x="152" y="144" width="148" height="132" rx="58" fill="url(#advBody)" stroke="#CBDAD4" stroke-width="2"/>
<circle cx="226" cy="198" r="22" fill="#0E8A72"/><circle cx="226" cy="198" r="15" fill="none" stroke="#9BF0E4" stroke-width="3"/>
<path d="M226 188 L234 198 L226 208 L218 198 Z" fill="#E9FFFD"/>
<path d="M160 190 Q120 170 104 128" fill="none" stroke="#FFFFFF" stroke-width="18" stroke-linecap="round"/>
<path d="M160 190 Q120 170 104 128" fill="none" stroke="#CBDAD4" stroke-width="2" stroke-linecap="round" opacity=".6"/>
<g transform="translate(96 108)"><circle cx="8" cy="14" r="17" fill="#6FE3DA"/><circle cx="8" cy="14" r="11" fill="#CFFBF6"/>
<rect x="-12" y="-14" width="9" height="22" rx="4.5" fill="#6FE3DA"/><rect x="0" y="-22" width="9" height="26" rx="4.5" fill="#6FE3DA"/>
<rect x="12" y="-20" width="9" height="26" rx="4.5" fill="#6FE3DA"/><rect x="23" y="-12" width="8" height="20" rx="4" fill="#6FE3DA"/></g>
<path d="M296 196 Q318 230 312 276" fill="none" stroke="#FFFFFF" stroke-width="17" stroke-linecap="round"/>
<circle cx="312" cy="284" r="13" fill="#6FE3DA"/>
<rect x="352" y="22" width="236" height="92" rx="20" fill="#FFFFFF" stroke="#D5E3DC" stroke-width="2"/>
<path d="M360 96 L330 128 L384 112 Z" fill="#FFFFFF" stroke="#D5E3DC" stroke-width="2"/>
<rect x="356" y="94" width="40" height="14" fill="#FFFFFF"/>
<text x="372" y="62" font-family="Manrope, DM Sans, sans-serif" font-size="20" font-weight="700" fill="#10231F">I'm here to help you</text>
<text x="372" y="92" font-family="Manrope, DM Sans, sans-serif" font-size="20" font-weight="700" fill="#10231F">find your perfect car! 🚗</text>
</svg>
""".strip().splitlines())


# ---------------------------------------------------------------------------
# Data loading (shared project loaders first, original loaders as a fallback)
# ---------------------------------------------------------------------------
def _stamp(path):
    try:
        return Path(path).stat().st_mtime if path else 0.0
    except OSError:
        return 0.0


def _row_keys(df, cols):
    """Hashable identity keys (name, year, km, price) used to match risk labels safely."""
    def part(key, numeric):
        column = cols.get(key)
        if not column or column not in df.columns:
            return None
        if numeric:
            values = pd.to_numeric(df[column], errors="coerce").round(0)
            return [None if pd.isna(v) else int(v) for v in values.tolist()]
        return [(_clean(v).casefold() or None) for v in df[column].tolist()]
    parts = [part("name", False), part("year", True), part("km", True), part("price", True)]
    if any(p is None for p in parts):
        return None
    return list(zip(*parts))


def _attach_recorded_risk(used, ucols, risk, rcols):
    """
    Add the recorded maintenance-risk label to the used-car data ONLY where the
    car is identified by name, year, kilometres and price. The previous page
    merged by row count alone, which is unsafe if the two files are ordered
    differently.
    """
    if risk is None or not rcols.get("risk") or ucols.get("risk"):
        return used, ucols, None
    used_keys, risk_keys = _row_keys(used, ucols), _row_keys(risk, rcols)
    if used_keys is None or risk_keys is None:
        return used, ucols, None
    labels = {}
    for key, label in zip(risk_keys, risk[rcols["risk"]].tolist()):
        if key[0] is None:
            continue
        labels.setdefault(key, set()).add(_clean(label))
    mapped = []
    for key in used_keys:
        found = labels.get(key)
        mapped.append(next(iter(found)) if found and len(found) == 1 else None)
    used = used.copy()
    used["maintenance_risk"] = mapped
    coverage = sum(1 for m in mapped if m) / max(len(mapped), 1)
    ucols = dict(ucols, risk="maintenance_risk")
    return used, ucols, coverage


@st.cache_data(show_spinner=False)
def load_advisor_data(used_stamp, ev_stamp, risk_stamp):
    from database.data_loader import load_dataset

    used, _p1, _e1 = load_dataset("used")
    ev, _p2, _e2 = load_dataset("ev")
    risk, _p3, _e3 = load_dataset("risk")

    root = _find_project_root()
    if used is None:
        used, _ = _load_csv(root, [Path("data/cleaned/used_cars_cleaned.csv"), Path("data/used_cars_cleaned.csv"),
                                   Path("used_cars_cleaned.csv")], ["used_cars_cleaned.csv"])
    if ev is None:
        ev, _ = _load_csv(root, [Path("data/cleaned/india_ev_cleaned.csv"), Path("data/india_ev_cleaned.csv"),
                                 Path("india_ev_cleaned.csv")], ["india_ev_cleaned.csv", "*ev*cleaned*.csv"])
    if risk is None:
        risk, _ = _load_csv(root, [Path("data/cleaned/used_cars_maintenance_risk.csv"),
                                   Path("data/used_cars_maintenance_risk.csv"), Path("used_cars_maintenance_risk.csv")],
                            ["used_cars_maintenance_risk.csv"])
    if used is None:
        return None, {}, None, {}, None

    ucols = _map_columns(used, USED_ALIASES)
    ecols = _map_columns(ev, EV_ALIASES) if ev is not None else {}
    coverage = None
    if risk is not None:
        rcols = _map_columns(risk, {k: USED_ALIASES[k] for k in ("price", "name", "year", "km", "risk")})
        used, ucols, coverage = _attach_recorded_risk(used, ucols, risk, rcols)
    return used, ucols, ev, ecols, coverage


# ---------------------------------------------------------------------------
# AI estimate for the selected car (existing price model, verified record only)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def _price_resources():
    import joblib

    try:
        if not PRICE_MODEL_PATH.exists() or not PRICE_FEATURES_PATH.exists():
            return None, None
        return joblib.load(PRICE_MODEL_PATH), list(joblib.load(PRICE_FEATURES_PATH))
    except Exception:
        return None, None


def _pick(df, names):
    lookup = {_normalise_name(c): c for c in df.columns}
    for name in names:
        if _normalise_name(name) in lookup:
            return lookup[_normalise_name(name)]
    return None


@st.cache_data(show_spinner=False)
def estimate_for_record(index, used_stamp, ev_stamp, risk_stamp, eng_stamp, model_stamp):
    """Model estimate for one car, or None when it cannot be verified or predicted."""
    model, features = _price_resources()
    if model is None or not features or not ENGINEERED_PATH.exists():
        return None
    used, ucols, _ev, _ecols, _cov = load_advisor_data(used_stamp, ev_stamp, risk_stamp)
    if used is None or index not in used.index:
        return None
    try:
        engineered = pd.read_csv(ENGINEERED_PATH)
        engineered.columns = [str(c).strip() for c in engineered.columns]
    except Exception:
        return None
    if any(f not in engineered.columns for f in features) or len(engineered) != len(used):
        return None

    pairs = []
    for key, names, numeric_field in (("price", ["sale_price", "selling_price", "price"], True),
                                      ("name", ["car_name", "name"], False),
                                      ("year", ["yr_mfr", "year", "manufacturing_year"], True),
                                      ("km", ["kms_run", "km_driven", "kilometers_driven"], True)):
        used_col, eng_col = ucols.get(key), _pick(engineered, names)
        if used_col and eng_col:
            pairs.append((key, used_col, eng_col, numeric_field))
    if not any(p[0] == "price" for p in pairs):
        return None
    # Every row must agree on price (tolerant). Other shared fields must agree
    # too unless they are clearly stored in a different form (e.g. scaled).
    for key, used_col, eng_col, numeric_field in pairs:
        if numeric_field:
            a = pd.to_numeric(used[used_col], errors="coerce").to_numpy(dtype=float)
            b = pd.to_numeric(engineered[eng_col], errors="coerce").to_numpy(dtype=float)
            agree = np.isclose(a, b, rtol=1e-5, atol=0.01) | (np.isnan(a) & np.isnan(b))
        else:
            agree = (used[used_col].astype(str).str.strip().str.casefold().to_numpy()
                     == engineered[eng_col].astype(str).str.strip().str.casefold().to_numpy())
        if key == "price" and not agree.all():
            return None
        if key != "price" and agree.mean() >= 0.995 and not agree.all():
            return None
    try:
        position = used.index.get_loc(index)
        if not isinstance(position, (int, np.integer)):
            return None
        row = engineered.iloc[[int(position)]][features].apply(pd.to_numeric, errors="coerce")
        if row.isna().any().any():
            return None
        value = float(model.predict(row)[0])
    except Exception:
        return None
    return value if np.isfinite(value) and value > 0 else None


# ---------------------------------------------------------------------------
# Selected-car context
# ---------------------------------------------------------------------------
def _shared_vehicle(ss):
    """The dict some pages (e.g. Recommendations) store for the chosen car."""
    for shared_key in ("ai_autoinsight_selected_car", "selected_car_for_prediction", "selected_car_for_maintenance"):
        value = ss.get(shared_key)
        if value is None:
            continue
        try:
            if isinstance(value, pd.DataFrame):
                value = value.iloc[0].to_dict() if not value.empty else {}
            elif isinstance(value, pd.Series):
                value = value.to_dict()
            elif isinstance(value, str):
                value = {"car_name": value}
            if isinstance(value, dict):
                for nested in ("car", "vehicle", "selected_car", "details"):
                    if isinstance(value.get(nested), (dict, pd.Series)):
                        value = value[nested]
                        if isinstance(value, pd.Series):
                            value = value.to_dict()
                        break
                if isinstance(value, dict):
                    return {str(k).strip().lower(): v for k, v in value.items()}
        except Exception:
            continue
    return {}


def _ctx_from_row(index, row, ucols, estimate):
    def get(key):
        column = ucols.get(key)
        return row[column] if column and column in row.index else None

    def number(key):
        value = pd.to_numeric(get(key), errors="coerce")
        return None if pd.isna(value) else float(value)

    year = number("year")
    return {
        "index": int(index), "name": _clean(get("name")) or _clean(get("brand")),
        "year": None if year is None else int(year), "km": number("km"), "price": number("price"),
        "fuel": _clean(get("fuel")), "trans": _clean(get("transmission")), "city": _clean(get("city")),
        "body": _clean(get("body")), "owners": number("owners"),
        "risk": _clean(get("risk")).title(), "fitness": _clean(get("fitness")), "estimate": estimate,
    }


def build_context(ss, used, ucols, stamps):
    raw = ss.get("selected_car_record")
    try:
        index = int(raw) if raw is not None else None
    except (TypeError, ValueError):
        index = None
    if index is not None and index in used.index:
        estimate = estimate_for_record(index, stamps["used"], stamps["ev"], stamps["risk"], _stamp(ENGINEERED_PATH), _stamp(PRICE_MODEL_PATH))
        return _ctx_from_row(index, used.loc[index], ucols, estimate)

    shared = _shared_vehicle(ss)
    name = next((_clean(shared[k]) for k in ("car_name", "name", "vehicle_name", "model_name", "car", "model")
                 if k in shared and _clean(shared[k])), "")
    if not name:
        return None
    name_col = ucols.get("name")
    if name_col and name_col in used.columns:
        match = used[_norm_series(used[name_col]) == name.casefold()]
        for keys, column in ((("yr_mfr", "year", "manufacturing_year"), ucols.get("year")),
                             (("fuel_type", "fuel"), ucols.get("fuel")),
                             (("city", "registered_city"), ucols.get("city"))):
            value = next((_clean(shared[k]) for k in keys if k in shared and _clean(shared[k])), "")
            if value and column and column in match.columns and len(match) > 1:
                narrowed = match[_norm_series(match[column]) == value.casefold()]
                if not narrowed.empty:
                    match = narrowed
        if len(match) == 1:
            index = match.index[0]
            estimate = estimate_for_record(int(index), stamps["used"], stamps["ev"], stamps["risk"], _stamp(ENGINEERED_PATH), _stamp(PRICE_MODEL_PATH))
            return _ctx_from_row(index, match.iloc[0], ucols, estimate)
    year = pd.to_numeric(next((shared[k] for k in ("yr_mfr", "year") if k in shared), None), errors="coerce")
    return {"index": None, "name": name, "year": None if pd.isna(year) else int(year), "km": None, "price": None,
            "fuel": _clean(shared.get("fuel_type") or shared.get("fuel")), "trans": "", "city": _clean(shared.get("city")),
            "body": "", "owners": None, "risk": "", "fitness": "", "estimate": None}


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
def _render_streamlit_app():
    from database.nebula import car_image_html, footer, inject_theme, require_login, top_nav

    st.set_page_config(
        page_title="AI Car Advisor | AI-AutoInsight",
        page_icon="🚗",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    top_nav(active="AI Advisor")
    inject_theme()
    require_login()
    st.markdown(ADVISOR_CSS, unsafe_allow_html=True)
    ss = st.session_state
    E = html.escape

    def flat(markup):
        return " ".join(line.strip() for line in str(markup).strip().splitlines() if line.strip())

    def render(markup):
        st.markdown(flat(markup), unsafe_allow_html=True)

    def go_to_page(key):
        for candidate in PAGE_TARGETS[key]:
            if (PROJECT_ROOT / candidate).is_file():
                st.switch_page(candidate)
                return
        st.warning(f"The {PAGE_NAMES[key]} page could not be found.")

    # ---------------- data ----------------
    from database.data_loader import locate

    stamps = {"used": _stamp(locate("used")), "ev": _stamp(locate("ev")), "risk": _stamp(locate("risk"))}
    used, ucols, ev, ecols, risk_coverage = load_advisor_data(stamps["used"], stamps["ev"], stamps["risk"])

    if used is None:
        st.error("I couldn't find the used-car dataset (used_cars_cleaned.csv). Place it in data/cleaned/ in the AI-AutoInsight project.")
        st.stop()
    if not ucols.get("price"):
        st.error("The used-car dataset loaded, but I couldn't recognise its price column.")
        st.write("Columns found:", list(used.columns))
        st.stop()

    with st.sidebar:
        st.markdown("### About this advisor")
        st.caption(f"Answers are calculated from {len(used):,} listed cars"
                   + (" and the EV dataset." if ev is not None else "."))
        if ev is None:
            st.info("Some EV-specific answers may be unavailable right now.")

    ctx = build_context(ss, used, ucols, stamps)

    # ---------------- session state ----------------
    ss.setdefault("advisor_history", [])
    ss.setdefault("adv_seq", 0)
    ss.setdefault("adv_confirm_new", False)
    ss.setdefault("adv_unread_count", 0)
    ss.setdefault("adv_jump_latest", False)
    def queue_question(text):
        ss["adv_pending"] = text

    def ask_cb(text):
        queue_question(text)

    # ---------------- hero ----------------
    hero_text, hero_sent = "", False
    with st.container(key="adv_hero"):
        left, right = st.columns([1.12, 1], vertical_alignment="center", gap="medium")
        with left:
            render('<h1 class="adv-title">AI Car Advisor</h1>'
                   '<p class="adv-sub">Ask anything about cars. Get instant help!</p>')
            with st.form("adv_form", clear_on_submit=True):
                c_in, c_btn = st.columns([8.5, 1], vertical_alignment="center", gap="small")
                with c_in:
                    hero_text = st.text_input(
                        "Ask the AI Car Advisor", key="adv_input", label_visibility="collapsed",
                        placeholder="e.g. Which car is best under 10 lakhs?", max_chars=MAX_QUESTION_CHARS,
                    )
                with c_btn:
                    hero_sent = st.form_submit_button("❯")
            if hero_sent and not hero_text.strip():
                st.caption("Please type a question first, or pick one of the suggestions below.")
        with right:
            render(ROBOT_HERO_SVG)

    # ---------------- suggestion chips ----------------
    render('<div class="adv-eyebrow">Try asking</div>')
    popular = []
    model_col = ucols.get("model") or ucols.get("name")
    if model_col:
        popular = [v for v in used[model_col].astype(str).value_counts().index[:2]]
    compare_q = f"Compare {popular[0]} and {popular[1]}" if len(popular) == 2 else "Compare two cars"
    suggestions = [
        ("Find the best car under ₹5 lakh", "Find the best car under ₹5 lakh"),
        ("Recommend a family car", "Recommend a family car"),
        ("Best mileage cars", "Best mileage cars"),
        ("Petrol vs Diesel", "Petrol vs Diesel"),
        (compare_q, compare_q),
        ("Is a car overpriced?", "Is this car worth its asking price?"),
        ("Tips before buying a used car", "Tips before buying a used car"),
    ]
    with st.container(key="adv_chips"):
        chip_cols = st.columns(len(suggestions), gap="small")
        for column, (label, question) in zip(chip_cols, suggestions):
            with column:
                st.button(label, key=f"adv_chip_{label}", use_container_width=True,
                          on_click=ask_cb, args=(question,))

    # ---------------- layout: chat (left) and tools (right) ----------------
    chat_col, tools_col = st.columns([2.15, 1], gap="large")

    # ----- right column first so its form submit is known before the chat renders -----
    finder_request = None
    with tools_col:
        if ctx:
            facts = []
            if ctx.get("year"):
                facts.append(f'<span class="adv-chip">{ctx["year"]}</span>')
            for key in ("fuel", "trans"):
                if ctx.get(key):
                    facts.append(f'<span class="adv-chip">{E(_title(ctx[key]))}</span>')
            if ctx.get("km") is not None:
                facts.append(f'<span class="adv-chip">{E(_kms(ctx["km"]))}</span>')
            if ctx.get("city"):
                facts.append(f'<span class="adv-chip gold">📍 {E(_title(ctx["city"]))}</span>')
            if ctx.get("risk"):
                facts.append(f'<span class="adv-chip gold">Maintenance risk: {E(ctx["risk"])}</span>')
            price_line = f'<div style="font-weight:800;color:#064E43;font-size:1.2rem;margin-top:6px;">{E(inr(ctx["price"]))}</div>' if ctx.get("price") else ""
            render(f"""
                <div class="adv-panel"><div class="adv-eyebrow" style="margin-top:0;">Your selected car</div>
                <h4>{E(_title(ctx.get("name"), "Selected car"))}</h4>{price_line}<div>{"".join(facts)}</div>
                <div class="adv-muted" style="margin-top:8px;">Ask about this car and I will use its actual details.</div></div>
            """)
            ctx_questions = [
                ("Is it worth the price?", "Is this car worth its asking price?"),
                ("Pros and cons", "What are the pros and cons of this car?"),
                ("What to inspect", "What should I inspect on this car before buying?"),
                ("Maintenance outlook", "What are the maintenance risks of this car?"),
            ]
            with st.container(key="adv_ctx_actions"):
                qa, qb = st.columns(2, gap="small")
                for i, (label, question) in enumerate(ctx_questions):
                    with (qa if i % 2 == 0 else qb):
                        st.button(label, key=f"adv_ctxq_{i}", use_container_width=True, on_click=ask_cb, args=(question,))
                if ctx.get("index") is not None:
                    st.markdown("**Take this car further**")
                    if st.button("Check fair price", type="primary", use_container_width=True, key="adv_ctx_price"):
                        ss["selected_car_record"] = int(ctx["index"])
                        go_to_page("price")
                    a1, a2 = st.columns(2, gap="small")
                    with a1:
                        if st.button("Maintenance & resale", use_container_width=True, key="adv_ctx_care"):
                            ss["selected_car_record"] = int(ctx["index"])
                            go_to_page("care")
                    with a2:
                        if st.button("Compare cars", use_container_width=True, key="adv_ctx_compare"):
                            picks = []
                            for item in ss.get("cmp_pick", []):
                                try:
                                    picks.append(int(item))
                                except (TypeError, ValueError):
                                    pass
                            if int(ctx["index"]) in picks:
                                ss["cmp_pick"] = picks
                                go_to_page("compare")
                            elif len(picks) >= MAX_COMPARE_CARS:
                                st.warning(f"Your comparison already has {MAX_COMPARE_CARS} cars. Remove one in Compare Cars first.")
                            else:
                                ss["cmp_pick"] = picks + [int(ctx["index"])]
                                go_to_page("compare")
                    if st.button("Browse similar cars", use_container_width=True, key="adv_ctx_similar"):
                        if ctx.get("name"):
                            ss["homepage_car_query"] = ctx["name"]
                        go_to_page("browse")
        else:
            render("""
                <div class="adv-panel"><div class="adv-eyebrow" style="margin-top:0;">Your selected car</div>
                <h4>No car selected</h4>
                <div class="adv-muted">Open a car in Browse Used Cars, or tap <b>Ask about this car</b> on a result,
                and I will answer questions about it using its real details.</div></div>
            """)
            if st.button("Browse Used Cars", type="primary", use_container_width=True, key="adv_nocar_browse"):
                go_to_page("browse")

        # ---- Quick car finder ----
        with st.container(key="adv_finder"):
            st.markdown("#### Quick car finder")
            st.caption("Choose what matters and I will rank real listings from the data.")
            budget_options = {"Any budget": None, "Up to ₹2 lakh": 2e5, "Up to ₹3 lakh": 3e5, "Up to ₹4 lakh": 4e5,
                              "Up to ₹5 lakh": 5e5, "Up to ₹6 lakh": 6e5, "Up to ₹8 lakh": 8e5, "Up to ₹10 lakh": 1e6,
                              "Up to ₹15 lakh": 1.5e6, "Up to ₹20 lakh": 2e6}
            usage_options = {"Any": None, "City driving": "city", "Family": "family", "Long drives": "highway", "First car": "first"}

            def options_for(key):
                column = ucols.get(key)
                if not column or column not in used.columns:
                    return []
                values = used[column].dropna().astype(str).str.strip()
                values = values[~values.str.lower().isin(["unknown", "nan", "none", ""])]
                counts = values.value_counts()
                return [v for v in counts.index if counts[v] >= MIN_GROUP]

            with st.form("adv_finder_form"):
                f_budget = st.selectbox("Budget", list(budget_options), key="adv_f_budget")
                f_fuel = st.multiselect("Fuel type", options_for("fuel"), format_func=_title, key="adv_f_fuel")
                f_trans = st.multiselect("Transmission", options_for("transmission"), format_func=_title, key="adv_f_trans")
                f_body = st.multiselect("Body style", options_for("body"), format_func=_title, key="adv_f_body")
                city_choices = options_for("city")
                f_city = st.selectbox("City", ["Any city"] + city_choices,
                                      format_func=lambda v: v if v == "Any city" else _title(v), key="adv_f_city") if city_choices else "Any city"
                f_usage = st.selectbox("How will you use it?", list(usage_options), key="adv_f_usage")
                f_risk = st.checkbox("Prefer lower maintenance risk", key="adv_f_risk") if ucols.get("risk") else False
                find_clicked = st.form_submit_button("Find cars", type="primary", use_container_width=True)
            if find_clicked:
                finder_request = {
                    "budget": budget_options[f_budget], "fuels": f_fuel or None, "trans": f_trans or None,
                    "bodies": f_body or None, "city": None if f_city == "Any city" else f_city,
                    "usage": usage_options[f_usage], "prefer_low_risk": bool(f_risk),
                    "summary": " · ".join(x for x in [
                        None if budget_options[f_budget] is None else f_budget,
                        ", ".join(_title(v) for v in f_fuel) or None, ", ".join(_title(v) for v in f_trans) or None,
                        ", ".join(_title(v) for v in f_body) or None,
                        None if f_city == "Any city" else _title(f_city),
                        None if usage_options[f_usage] is None else f_usage,
                        "lower maintenance risk" if f_risk else None] if x) or "no filters",
                }
            st.caption("Seating capacity and fuel economy (km/l) are not in the data, so they are not available as filters.")

    # ----- left column: conversation -----
    def add_message(role, text, **extra):
        ss["adv_seq"] += 1
        item = {"id": ss["adv_seq"], "role": role, "text": text, "table": None, "cars": [], "actions": [], "note": None}
        item.update(extra)
        ss["advisor_history"].append(item)

    def answer_question(question):
        question = question.strip()[:MAX_QUESTION_CHARS]
        if not question:
            return
        # ignore an identical question sent again within a second (double Enter / double click)
        last = ss.get("adv_last_sent")
        now = time.monotonic()
        if last and last[0] == question and now - last[1] < 1.0:
            return
        ss["adv_last_sent"] = (question, now)
        add_message("user", question)
        try:
            with st.spinner("Looking through the car data…"):
                result = advise(question, used, ucols, ev=ev, ecols=ecols, ctx=ctx)
            add_message("assistant", str(result.get("text") or "I couldn't create an answer for that question."),
                        table=result.get("table"), cars=result.get("cars") or [],
                        actions=result.get("actions") or [], note=result.get("note"))
        except Exception:
            add_message("assistant", "I couldn't complete that analysis just now. Please try rephrasing your question or try again in a moment.")

    def answer_finder(request):
        add_message("user", f"Car finder: {request['summary']}")
        try:
            with st.spinner("Finding matching cars…"):
                df = _prepare(used, ucols)
                result = finder_result(
                    df, ucols, budget=request["budget"], fuels=request["fuels"], trans=request["trans"],
                    bodies=request["bodies"], city=request["city"], usage=request["usage"],
                    prefer_low_risk=request["prefer_low_risk"])
            add_message("assistant", result["text"], table=result["table"], cars=result["cars"],
                        actions=result["actions"], note=result["note"])
        except Exception:
            add_message("assistant", "I couldn't run the car finder just now. Please try again in a moment.")

    def perform_action(action):
        kind, payload = action.get("kind"), action.get("payload") or {}
        if kind == "browse":
            if payload.get("query"):
                ss["homepage_car_query"] = payload["query"]
            go_to_page("browse")
        elif kind in ("price", "care"):
            index = payload.get("index", ctx.get("index") if ctx else None)
            if index is not None:
                ss["selected_car_record"] = int(index)
            go_to_page(kind)
        elif kind == "compare":
            picks = [int(i) for i in payload.get("picks", [])][:MAX_COMPARE_CARS]
            ss["cmp_pick"] = picks
            go_to_page("compare")
        elif kind == "ask":
            queue_question(payload.get("q", ""))
            st.rerun()

    with chat_col:
        with st.container(key="adv_chat_tools"):
            top_left, top_right = st.columns([3.2, 1], vertical_alignment="center", gap="small")
            with top_left:
                render('<div class="adv-role">🤖 <span><b>AI Car Advisor</b> · I answer from AI-AutoInsight\'s listing data. '
                       'I am not a mechanic or a financial adviser.</span></div>')
            with top_right:
                if ss["advisor_history"]:
                    if st.button("New chat", key="adv_new_chat", use_container_width=True):
                        ss["adv_confirm_new"] = True
            if ss.get("adv_confirm_new"):
                st.warning("Clear this conversation and start a new chat?")
                c1, c2, _spacer = st.columns([1, 1, 2], gap="small")
                with c1:
                    if st.button("Yes, clear it", key="adv_confirm_yes", use_container_width=True):
                        ss["advisor_history"] = []
                        ss["adv_confirm_new"] = False
                        ss.pop("adv_last_sent", None)
                        st.rerun()
                with c2:
                    if st.button("Cancel", key="adv_confirm_no", use_container_width=True):
                        ss["adv_confirm_new"] = False
                        st.rerun()

        # process whatever was asked in this run (hero form, chip, or finder)
        pending = ss.pop("adv_pending", None)
        if hero_sent and hero_text.strip():
            pending = hero_text
        if pending:
            answer_question(pending)
        if finder_request:
            answer_finder(finder_request)

        with st.container(key="adv_chat"):
            if not ss["advisor_history"]:
                with st.chat_message("assistant", avatar="🤖"):
                    st.markdown("Hi! I'm your AI Car Advisor. I can help you find cars, compare them, check whether a "
                                "price looks fair and prepare for a purchase, using the real data in this project.")
                    if ctx:
                        st.markdown(f"I can see you are looking at the **{_ctx_title(ctx)}**. Ask me about it, or ask a general question.")
                    st.markdown(HELP_TEXT)

            for item in ss["advisor_history"]:
                is_user = item.get("role") == "user"
                with st.chat_message(item.get("role", "assistant"), avatar="🙂" if is_user else "🤖"):
                    st.markdown(item.get("text", ""))
                    if is_user:
                        continue
                    if item.get("table") is not None:
                        st.dataframe(item["table"], use_container_width=True, hide_index=True)
                    cars = item.get("cars") or []
                    if cars:
                        card_cols = st.columns(len(cars), gap="small")
                        for position, (column, car) in enumerate(zip(card_cols, cars)):
                            with column:
                                meta = " · ".join(x for x in [
                                    str(car["year"]) if car.get("year") else "", _kms(car["km"]) if car.get("km") is not None else "",
                                    _title(car["fuel"], ""), _title(car["trans"], "")] if x)
                                risk_chip = f'<span class="adv-chip gold">Risk: {E(car["risk"])}</span>' if car.get("risk") else ""
                                render(f"""
                                    <div class="adv-card"><div class="adv-card-img">{car_image_html(car.get("name") or "car")}</div>
                                    <div class="adv-card-body"><div class="adv-card-name">{E(_title(car.get("name"), "Used car"))}</div>
                                    <div class="adv-card-price">{E(inr(car["price"])) if car.get("price") else "Price unavailable"}</div>
                                    <div class="adv-card-meta">{E(meta)}</div>
                                    <div class="adv-card-meta">📍 {E(_title(car.get("city"), "Location not listed"))}</div>{risk_chip}</div></div>
                                """)
                                if st.button("Ask about this car", key=f"adv_{item['id']}_ask_{position}", use_container_width=True):
                                    ss["selected_car_record"] = int(car["index"])
                                    queue_question("What are the pros and cons of this car?")
                                    st.rerun()
                                if st.button("Check price", key=f"adv_{item['id']}_price_{position}", type="primary", use_container_width=True):
                                    ss["selected_car_record"] = int(car["index"])
                                    go_to_page("price")
                    if item.get("note"):
                        render(f'<div class="adv-note">{E(item["note"])}</div>')
                    actions = item.get("actions") or []
                    if actions:
                        action_cols = st.columns(min(len(actions), 3), gap="small")
                        for position, action in enumerate(actions):
                            with action_cols[position % len(action_cols)]:
                                if st.button(action["label"], key=f"adv_{item['id']}_act_{position}", use_container_width=True):
                                    perform_action(action)

    footer()


if __name__ == "__main__":
    _render_streamlit_app()