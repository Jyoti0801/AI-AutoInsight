"""
AI-AutoInsight | Compare Cars page
File: pages/comparison.py

Upgrade of the existing comparison page. It implements the approved combined
Compare Cars design: selected-count bar (Swap / Only Differences / Clear),
two-to-four comparison cards with Remove buttons, VS badge, Compare Now,
Specification Breakdown with difference chips, AI fair value and deal badge,
AI Best-Value Recommendation, and "Add a car" (max 4).

Kept from the previous version:
  * the same dataset loader, column mapping and `cmp_pick` session-state list
    (shared with Browse Cars / app.py)
  * duplicate protection, replace-a-car, brand filter and name search
  * the side-by-side table, quick-summary pills and priority-based match
  * the verified ML price model logic (gradient_boosting_price_model.pkl)

Depends only on helpers that already exist:
  database.data_loader : find_col, load_dataset, numeric, resolve_columns
  database.nebula      : empty_state, footer, inject_theme, require_login, top_nav

Nothing in this file invents data. Anything the dataset or the model cannot
supply is shown as "Not available" or left out.
"""

import base64
import html
import io
import mimetypes
import re
import sys
from pathlib import Path
import os
import requests
from database.nebula import footer
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

# =========================================================
# UNSPLASH API CONFIGURATION
# =========================================================

load_dotenv(PROJECT_ROOT / ".env")

UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

import joblib
import numpy as np
import pandas as pd
import streamlit as st

from database.data_loader import find_col, load_dataset, numeric, resolve_columns
from database.nebula import (
    empty_state,
    footer,
    inject_theme,
    require_login,
    top_nav,
)

st.set_page_config(
    page_title="Compare Cars | AI-AutoInsight",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded",
)

top_nav(active="Compare Cars")
inject_theme()
require_login()

# ---------------------------------------------------------
# CONSTANTS
# ---------------------------------------------------------
MAX_CARS = 4  # same limit as Browse Cars / app.py (len(picks) >= 4)
MAX_OPTIONS = 300
DEAL_THRESHOLD_PCT = 3.0  # listed vs model estimate: beyond +/- this = deal / overpriced

FOREST = "#064E43"
GOLD = "#D9BC82"

MODEL_DIR = PROJECT_ROOT / "models"
DATA_DIR = PROJECT_ROOT / "data" / "cleaned"
IMAGES_DIR = PROJECT_ROOT / "images" / "cars"
DEFAULT_IMAGE = IMAGES_DIR / "default_car.png"
IMAGE_EXTENSIONS = (".webp", ".jpg", ".jpeg", ".png")

# Pages used by the card buttons (first file that exists is used).
BROWSE_PAGES = ["pages/discover_cars.py", "pages/browse_cars.py"]
VALUATION_PAGES = ["pages/price_prediction.py", "pages/predict_price.py"]
MAINTENANCE_PAGES = ["pages/maintenance.py", "pages/car_care.py"]

# Optional dataset columns. These rows appear only if the dataset has them.
RISK_COLUMN_NAMES = [
    "maintenance_risk_score",
    "maintenance_risk",
    "risk_score",
    "maintenance_score",
]
RESALE_COLUMN_NAMES = [
    "estimated_resale_value",
    "resale_value_3y",
    "resale_value_3_years",
    "resale_value",
    "resale_price",
]

ss = st.session_state
ss.setdefault("cmp_pick", [])
ss.setdefault("cmp_show", False)
ss.setdefault("cmp_only_differences", False)
ss.setdefault("cmp_adding", False)

# ---------------------------------------------------------
# STYLE (approved combined design)
# ---------------------------------------------------------
CSS = """
<style>
.stApp {
    background:
        radial-gradient(ellipse 42% 34% at 96% 10%, rgba(8,122,101,.15), transparent 70%),
        radial-gradient(ellipse 30% 26% at 100% 34%, rgba(8,122,101,.08), transparent 70%),
        #F7F7EF !important;
}
.cmpx-head { padding: 6px 0 2px 0; }
.cmpx-head h1 {
    font-size: clamp(32px, 3.6vw, 44px) !important;
    font-weight: 800 !important;
    letter-spacing: -.5px;
    color: #18332E !important;
    margin: 6px 0 4px 0 !important;
    padding: 0 !important;
    line-height: 1.1 !important;
}
.cmpx-head p { font-size: clamp(15px, 1.4vw, 17px); color: #5E7570; margin: 0 0 14px 0; }

/* back link */
.st-key-cmp_back button {
    background: transparent !important; border: none !important; box-shadow: none !important;
    padding: 0 !important; min-height: 0 !important; color: #087A65 !important;
}
.st-key-cmp_back button p { color: #087A65 !important; font-weight: 600 !important; font-size: 14px !important; }

/* selected-count bar */
.st-key-cmpx_bar {
    background: #FFFEFA; border: 1px solid #E4E6DA; border-radius: 18px;
    padding: 10px 16px; box-shadow: 0 10px 30px rgba(6,78,67,.10); margin-bottom: 18px;
}
.cmpx-count { font-weight: 700; color: #18332E; font-size: 16px; padding-top: 6px; }
.cmpx-count small { color: #5E7570; font-weight: 500; }
.st-key-cmp_swap button, .st-key-cmp_only button, .st-key-cmp_clear button {
    border: 1.5px solid __FOREST__ !important; background: transparent !important;
    color: __FOREST__ !important; border-radius: 999px !important; min-height: 38px;
    padding: 4px 14px !important; box-shadow: none !important;
}
.st-key-cmp_swap button p, .st-key-cmp_only button p, .st-key-cmp_clear button p {
    color: inherit !important; font-weight: 600 !important; font-size: 14px !important;
}
.st-key-cmp_swap button:hover, .st-key-cmp_only button:hover, .st-key-cmp_clear button:hover {
    background: #E3F1EA !important;
}
.st-key-cmp_only button[data-testid="stBaseButton-primary"] {
    background: __FOREST__ !important; color: #fff !important;
}
.st-key-cmp_only button[data-testid="stBaseButton-primary"] p { color: #fff !important; }
.st-key-cmp_swap button:disabled, .st-key-cmp_only button:disabled, .st-key-cmp_clear button:disabled { opacity: .4; }

/* comparison cards */
[class*="st-key-cmpx_card_"] {
    background: #FFFEFA; border: 1px solid #E4E6DA; border-radius: 26px;
    box-shadow: 0 10px 30px rgba(6,78,67,.10); padding: 6px 6px 12px 6px; overflow: hidden; gap: .25rem;
}
.cmpx-carno { font-size: 12px; letter-spacing: 1.2px; font-weight: 700; color: #5E7570; padding: 12px 12px 0 12px; }
[class*="st-key-cmp_remove_"] { display: flex; justify-content: flex-end; padding: 6px 12px 0 0; }
[class*="st-key-cmp_remove_"] button {
    background: transparent !important; border: 1px solid #E4E6DA !important; border-radius: 999px !important;
    min-height: 0 !important; padding: 2px 11px !important; color: #5E7570 !important; box-shadow: none !important;
}
[class*="st-key-cmp_remove_"] button p { font-size: 12px !important; color: inherit !important; }
[class*="st-key-cmp_remove_"] button:hover { color: #B4532A !important; border-color: #B4532A !important; }
.cmpx-img {
    margin: 4px 12px 0 12px; aspect-ratio: 16 / 9; border-radius: 18px;
    background: radial-gradient(ellipse at 50% 85%, #E3F1EA, transparent 70%);
    display: flex; align-items: center; justify-content: center; overflow: hidden;
}
.cmpx-img img { max-width: 92%; max-height: 100%; object-fit: contain; }
.cmpx-noimg { font-size: 54px; color: #71817A; }
.cmpx-body { padding: 10px 18px 4px 18px; text-align: center; }
.cmpx-name { font-size: clamp(18px, 1.8vw, 22px); font-weight: 800; color: #18332E; line-height: 1.2; }
.cmpx-loc { color: #5E7570; font-size: 14px; margin-top: 2px; }
.cmpx-lbl { font-size: 12px; letter-spacing: 1px; color: #5E7570; margin-top: 12px; font-weight: 600; }
.cmpx-price { font-size: clamp(24px, 2.4vw, 30px); font-weight: 800; color: #18332E; }
.cmpx-fair { font-size: 16px; font-weight: 600; color: #18332E; margin-top: 4px; }
.cmpx-deal { margin: 8px 0 10px 0; padding: 8px 12px; border-radius: 12px; font-weight: 700; font-size: 14px; }
.cmpx-deal.good { background: __FOREST__; color: #fff; }
.cmpx-deal.good b { color: __GOLD__; }
.cmpx-deal.bad { background: #FBEBE2; color: #B4532A; }
.cmpx-deal.fair { background: #E3F1EA; color: #087A65; }
.cmpx-chip {
    display: inline-block; border-radius: 999px; font-size: 12px; font-weight: 700; padding: 3px 10px;
    background: #E3F1EA; color: #087A65; margin: 2px 3px; vertical-align: middle;
}
.cmpx-chip.g { background: __FOREST__; color: #fff; }
.cmpx-specwrap { border-top: 1px solid #E4E6DA; padding: 4px 18px 2px 18px; margin: 4px 6px 0 6px; }
.cmpx-sh { font-size: 12px; letter-spacing: 1.2px; font-weight: 700; color: #5E7570; padding: 10px 0 4px 0; }
.cmpx-row {
    display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
    padding: 8px 0; border-bottom: 1px dashed #E4E6DA; font-size: 15px;
}
.cmpx-row:last-child { border-bottom: none; }
.cmpx-row span:first-child { color: #5E7570; }
.cmpx-row b { font-weight: 700; color: #18332E; }
[class*="st-key-cmp_val_"] button {
    background: __FOREST__ !important; border: 1.5px solid __FOREST__ !important; border-radius: 14px !important;
    min-height: 46px; box-shadow: none !important;
}
[class*="st-key-cmp_val_"] button p { color: #fff !important; font-weight: 700 !important; font-size: 15px !important; }
[class*="st-key-cmp_val_"] button:hover { background: #087A65 !important; }
[class*="st-key-cmp_maint_"] button {
    background: transparent !important; border: 1.5px solid __FOREST__ !important; border-radius: 14px !important;
    min-height: 46px; box-shadow: none !important;
}
[class*="st-key-cmp_maint_"] button p { color: __FOREST__ !important; font-weight: 700 !important; font-size: 15px !important; }
[class*="st-key-cmp_maint_"] button:hover { background: #E3F1EA !important; }
[class*="st-key-cmpx_card_"] .stButton { padding: 0 14px; }

/* empty slot */
.cmpx-empty {
    border: 2px dashed rgba(217,188,130,.9); background: rgba(255,254,250,.7); border-radius: 26px;
    min-height: 360px; display: flex; flex-direction: column; align-items: center; justify-content: center;
    color: #25302D; text-align: center; margin-bottom: 8px;
}
.cmpx-empty .cmpx-plus { font-size: 54px; color: __FOREST__; line-height: 1; }
.cmpx-empty .cmpx-name { margin-top: 12px; }

/* VS badge */
.cmpx-vs { display: flex; justify-content: center; padding-top: 170px; }
.cmpx-vs span {
    width: 64px; height: 64px; border-radius: 50%; background: __FOREST__; color: #fff;
    font-size: 20px; font-weight: 800; display: flex; align-items: center; justify-content: center;
    border: 4px solid #F7F7EF; box-shadow: 0 8px 24px rgba(6,78,67,.28);
}

/* Compare Now */
.st-key-cmpx_go { display: flex; justify-content: center; margin: 14px 0 10px 0; }
.st-key-cmpx_go button {
    background: __FOREST__ !important; border: none !important; border-radius: 999px !important;
    padding: 12px 38px !important; min-height: 52px; box-shadow: 0 10px 26px rgba(6,78,67,.26) !important;
}
.st-key-cmpx_go button p { color: #fff !important; font-size: 18px !important; font-weight: 700 !important; }
.st-key-cmpx_go button:disabled { opacity: .45; }
.cmpx-note { text-align: center; color: #71817A; font-size: 14px; margin-top: 4px; }

/* AI best-value recommendation */
.cmpx-rec {
    background: linear-gradient(135deg, __FOREST__, #073B37); color: #fff; border-radius: 26px;
    padding: 26px 30px; border: 1px solid __GOLD__; box-shadow: 0 10px 30px rgba(6,78,67,.10); margin-top: 8px;
}
.cmpx-rec h3 { margin: 0 0 10px 0 !important; padding: 0 !important; letter-spacing: 1.2px; font-size: 13px !important; color: __GOLD__ !important; }
.cmpx-rec .cmpx-top { font-size: clamp(19px, 2vw, 24px); font-weight: 800; margin-bottom: 10px; color: #fff; }
.cmpx-rec ul { padding: 0; margin: 0 0 12px 0; }
.cmpx-rec li { list-style: none; margin: 7px 0; font-size: 15px; line-height: 1.45; color: #fff; }
.cmpx-rec li:before { content: "✔ "; color: __GOLD__; }
.cmpx-rec .cmpx-verdict { border-top: 1px solid rgba(217,188,130,.5); padding-top: 12px; font-size: 15px; line-height: 1.5; color: #fff; }
.cmpx-rec .cmpx-fine { margin-top: 10px; font-size: 12px; opacity: .75; color: #fff; }

/* Add a car */
.st-key-cmp_add_open { margin-top: 18px; }
.st-key-cmp_add_open button {
    border: 2px dashed __GOLD__ !important; background: transparent !important; border-radius: 18px !important;
    padding: 14px 26px !important; min-height: 52px; box-shadow: none !important;
}
.st-key-cmp_add_open button p { color: __FOREST__ !important; font-weight: 700 !important; font-size: 15px !important; }
.st-key-cmp_add_open button:hover { background: #E3F1EA !important; }
.st-key-cmp_add_open button:disabled { opacity: .5; }

/* details section (after Compare Now) */
.cmpx-sec { font-size: 24px; font-weight: 800; color: #18332E; margin: 34px 0 10px 0; }
.cmpx-pills { display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 10px; }
.cmpx-pill {
    flex: 1 1 220px; background: #FFFEFA; border: 1px solid #E4E6DA; border-left: 5px solid __GOLD__;
    border-radius: 16px; padding: 14px 18px; box-shadow: 0 6px 20px rgba(6,78,67,.06);
}
.cmpx-pill small { display: block; color: #71817A; font-weight: 700; letter-spacing: .5px; text-transform: uppercase; font-size: 11px; }
.cmpx-pill b { font-size: 17px; color: #18332E; }
.cmpx-tablewrap { overflow-x: auto; }
table.cmpx-table {
    width: 100%; border-collapse: separate; border-spacing: 0; background: #FFFEFA; border-radius: 18px;
    overflow: hidden; box-shadow: 0 10px 30px rgba(6,78,67,.07);
}
.cmpx-table th { background: __FOREST__; color: #fff; padding: 14px 16px; text-align: left; font-weight: 700; }
.cmpx-table th small { display: block; font-weight: 500; opacity: .8; }
.cmpx-table td { padding: 12px 16px; border-top: 1px solid #E4E6DA; color: #25302D; font-weight: 600; }
.cmpx-table td:first-child { color: #71817A; font-weight: 700; }
.cmpx-table tr.cmpx-diff td { background: #EAF4EE; }
.cmpx-best {
    display: inline-block; margin-left: 8px; padding: 2px 9px; border-radius: 999px;
    background: __GOLD__; color: #3B2F10; font-size: 11px; font-weight: 800;
}
.cmpx-winner {
    background: #FFFEFA;
    border: 1px solid #E4E6DA;
    border-left: 6px solid __FOREST__;
    border-radius: 16px;
    padding: 16px 20px;
    margin-top: 12px;
    color: #25302D !important;
}

.cmpx-winner b {
    color: __FOREST__ !important;
    font-size: 18px;
}

.cmpx-winner div {
    color: #25302D !important;
    font-size: 15px;
    line-height: 1.6;
    margin-top: 5px;
}
@media (max-width: 640px) {
    .cmpx-vs { padding-top: 6px; padding-bottom: 6px; }
    .cmpx-rec { padding: 20px; }
}
/* Compare Now success / active state */
.cmpx-compare-active {
    background: #E3F1EA;
    border: 1px solid #A8CDBB;
    border-left: 5px solid __FOREST__;
    border-radius: 16px;
    padding: 15px 20px;
    margin: 12px 0 20px 0;
    color: #18332E;
    animation: cmpxReveal .45s ease-out;
}

.cmpx-compare-active strong {
    color: __FOREST__;
    font-size: 16px;
}

.cmpx-compare-active p {
    color: #526B63;
    margin: 4px 0 0 0;
    font-size: 14px;
}

@keyframes cmpxReveal {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
}
/* FIX: Find Your Best Match radio option text */
.st-key-cmp_priority label,
.st-key-cmp_priority label *,
.st-key-cmp_priority [role="radio"] *,
.st-key-cmp_priority p,
.st-key-cmp_priority span {
    color: #18332E !important;
    -webkit-text-fill-color: #18332E !important;
    opacity: 1 !important;
    visibility: visible !important;
}

/* Radio option labels */
.st-key-cmp_priority [data-testid="stRadio"] label {
    color: #18332E !important;
    background-color: transparent !important;
}
[class*="st-key-cmp_map_"] button {
    background: transparent !important;
    border: 1.5px solid __GOLD__ !important;
    border-radius: 14px !important;
    min-height: 46px;
    box-shadow: none !important;
}

[class*="st-key-cmp_map_"] button p {
    color: __FOREST__ !important;
    font-weight: 700 !important;
    font-size: 15px !important;
}

[class*="st-key-cmp_map_"] button:hover {
    background: #F6F0E2 !important;
}
</style>
"""
st.markdown(
    CSS.replace("__FOREST__", FOREST).replace("__GOLD__", GOLD),
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# SMALL HELPERS
# ---------------------------------------------------------
def esc(value):
    return html.escape(str(value), quote=True)


def clean_text(value):
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    cleaned = str(value).strip()
    return "" if cleaned.lower() in ("nan", "none", "null", "unknown") else cleaned


def title_if_plain(value):
    return value.title() if value and (value.islower() or value.isupper()) else value


def pretty(value):
    value = title_if_plain(value)
    return value.replace(" Cng", " CNG").replace(" Lpg", " LPG")


def inr_full(value):
    """₹ 7,10,000 (Indian digit grouping, as in the approved design)."""
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "Not available"
    if pd.isna(amount):
        return "Not available"
    whole = int(round(amount))
    digits = str(abs(whole))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        digits = ",".join(parts + [tail])
    return f"₹ {'-' if whole < 0 else ''}{digits}"


def ordinal_owner(value):
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return "Not available"
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix} owner"


def ordinal(n):
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def normalize_key(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value).lower()).strip("_")


def go_to_page(candidates, missing_message):
    """Open the first page file that exists (same approach as app.py)."""
    for candidate in candidates:
        if (PROJECT_ROOT / candidate).is_file():
            st.switch_page(candidate)
            return
    st.warning(missing_message)


# ---------------------------------------------------------
# LOAD EXISTING USED-CAR DATASET
# ---------------------------------------------------------
raw, path, error = load_dataset("used")


# ============================================================
# EV COMPARISON MODE
# Uses the same Compare Cars page, but keeps EV data separate
# from the existing used-car comparison and valuation logic.
# ============================================================

if st.session_state.get("cmp_mode") == "ev":
    ev_records = st.session_state.get("cmp_ev_records", [])

    st.title("Compare Electric Vehicles")
    st.caption(
        "Compare electric vehicles side by side to understand "
        "their price, driving range, battery and performance."
    )

    if not ev_records:
        st.warning("Your EV comparison selection is empty.")
        st.session_state["cmp_mode"] = "used"
        st.rerun()

    # Keep the comparison limited to four vehicles.
    ev_records = ev_records[:4]

    st.markdown(
        f"**{len(ev_records)} of 4 electric vehicles selected**"
    )

    top_col1, top_col2 = st.columns([1, 1])

    with top_col1:
        if st.button("← Back to EV Explorer", use_container_width=True):
            st.session_state.pop("cmp_ev_records", None)
            st.session_state["cmp_mode"] = "used"
            st.switch_page("pages/ev_analytics.py")

    with top_col2:
        if st.button("Clear EV Comparison", use_container_width=True):
            st.session_state.pop("cmp_ev_records", None)
            st.session_state["evx_compare"] = []
            st.session_state["cmp_mode"] = "used"
            st.rerun()

    st.divider()

    # Individual EV cards
    card_columns = st.columns(len(ev_records))

    for position, (column, vehicle) in enumerate(
        zip(card_columns, ev_records)
    ):
        with column:
            image_url = vehicle.get("img")
            if image_url:
                try:
                    st.image(image_url, use_container_width=True)
                except Exception:
                    st.caption("Vehicle image unavailable")

            vehicle_name = (
                vehicle.get("title")
                or vehicle.get("name")
                or "Electric Vehicle"
            )

            st.subheader(vehicle_name)

            brand = vehicle.get("brand")
            if brand:
                st.caption(str(brand))

            price = vehicle.get("price")
            if price is not None:
                st.metric("Price", str(price))

            if st.button(
                "Remove",
                key=f"remove_ev_compare_{position}",
                use_container_width=True,
            ):
                updated_records = [
                    record
                    for index, record in enumerate(ev_records)
                    if index != position
                ]
                st.session_state["cmp_ev_records"] = updated_records
                st.rerun()

    st.divider()
    st.subheader("EV Specification Breakdown")

    # Display only EV-specific fields. No used-car model is called here.
    comparison_rows = [
        ("Brand", "brand"),
        ("Vehicle", "title"),
        ("Category", "category"),
        ("Price", "price"),
        ("Driving Range", "range"),
        ("Battery Capacity", "battery"),
        ("Motor Power", "motor"),
        ("Energy Consumption", "energy_wh"),
    ]

    comparison_data = []

    for label, field in comparison_rows:
        row_data = {"Specification": label}

        for index, vehicle in enumerate(ev_records, start=1):
            value = vehicle.get(field)

            if value is None or value == "":
                value = "Not available"

            row_data[f"EV {index}"] = value

        comparison_data.append(row_data)

    st.dataframe(
        comparison_data,
        use_container_width=True,
        hide_index=True,
    )

    st.divider()
    st.subheader("Understand Your EV Choices")

    st.info(
        "Compare the driving range, battery capacity, motor power "
        "and price before choosing an electric vehicle. Actual range "
        "and charging performance can vary with driving conditions."
    )

    # Stop here so EV records never enter the used-car comparison,
    # used-car price prediction, or maintenance-risk calculations.
    st.stop()


if raw is None:
    empty_state("Used-car dataset unavailable", error)
    st.stop()

cols = resolve_columns(raw, "used")
cols["variant"] = find_col(raw, ["variant"])


def optional_column(names):
    try:
        return find_col(raw, names)
    except Exception:
        return None


cols["risk"] = optional_column(RISK_COLUMN_NAMES)
cols["resale"] = optional_column(RESALE_COLUMN_NAMES)

if not cols.get("price"):
    empty_state("Price column not found", f"Dataset: {path.name}")
    st.stop()

if not cols.get("name") and not cols.get("brand"):
    empty_state("Car name not found", "The used-car dataset needs a car name or brand column.")
    st.stop()

df = raw.copy()

for key in ("price", "km", "year", "owners"):
    column = cols.get(key)
    if column and column in df.columns:
        df[column] = numeric(df, column)

df = df[df[cols["price"]].notna() & (df[cols["price"]] > 0)].copy()

if df.empty:
    empty_state("No usable cars found", "The dataset contains no valid listed prices.")
    st.stop()

# Keep only valid, unique selections (Browse Cars stores dataset indices).
picks = []
for item in ss["cmp_pick"]:
    try:
        item = int(item)
    except (TypeError, ValueError):
        continue
    if item in df.index and item not in picks:
        picks.append(item)
picks = picks[:MAX_CARS]
ss["cmp_pick"] = picks
if len(picks) < 2:
    ss["cmp_show"] = False


def num(index, key):
    column = cols.get(key)
    if not column or column not in df.columns:
        return None
    try:
        value = float(df.at[index, column])
    except (TypeError, ValueError):
        return None
    return None if pd.isna(value) else value


def text(index, key):
    column = cols.get(key)
    if not column or column not in df.columns:
        return ""
    return clean_text(df.at[index, column])


def vehicle_title(index):
    name = text(index, "name") or text(index, "brand")
    return title_if_plain(name) if name else f"Vehicle {index}"


def full_title(index):
    """Year + name, as in the approved card title (e.g. 2019 Maruti Baleno)."""
    year = num(index, "year")
    return f"{int(year)} {vehicle_title(index)}" if year is not None else vehicle_title(index)


def vehicle_label(index):
    parts = [vehicle_title(index)]
    year = num(index, "year")
    km = num(index, "km")
    if year is not None:
        parts.append(str(int(year)))
    if km is not None:
        parts.append(f"{int(km):,} km")
    parts.append(inr_full(num(index, "price")))
    return " · ".join(parts) + f" · #{index}"


# ---------------------------------------------------------
# CAR IMAGES: exact local match -> default image -> neutral placeholder
# ---------------------------------------------------------
@st.cache_data(show_spinner=False)
def image_to_data_uri(path_str, mtime):
    try:
        from PIL import Image

        with Image.open(path_str) as img:
            if img.mode in ("RGBA", "LA", "P"):
                img = img.convert("RGBA")
                background = Image.new("RGB", img.size, (255, 255, 255))
                background.paste(img, mask=img.split()[-1])
                img = background
            else:
                img = img.convert("RGB")
            img.thumbnail((720, 480))
            buffer = io.BytesIO()
            img.save(buffer, "JPEG", quality=82)
            data, mime = buffer.getvalue(), "image/jpeg"
    except Exception:
        data = Path(path_str).read_bytes()
        mime = mimetypes.guess_type(path_str)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(data).decode()


# =========================================================
# CAR IMAGES: LOCAL -> UNSPLASH API -> DEFAULT
# =========================================================

def add_unsplash_tracking(url):
    if not url:
        return ""
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}utm_source=ai_autoinsight&utm_medium=referral"


@st.cache_data(ttl=3600, show_spinner=False)
def find_online_car_image(model_name, access_key):
    if not model_name or not access_key:
        return None

    for query in (f"{model_name} car", f"{model_name} automobile"):
        try:
            response = requests.get(
                "https://api.unsplash.com/search/photos",
                params={
                    "query": query,
                    "per_page": 10,
                    "orientation": "landscape",
                },
                headers={
                    "Authorization": f"Client-ID {access_key}",
                    "Accept-Version": "v1",
                },
                timeout=8,
            )

            if response.status_code == 429:
                return None

            response.raise_for_status()
            results = response.json().get("results", [])

            if not results:
                continue

            words = set(re.findall(r"[a-z0-9]+", model_name.lower()))
            words -= {
                "car", "cars", "automobile",
                "vehicle", "used", "new"
            }

            def match_score(photo):
                tags = photo.get("tags") or []

                metadata = " ".join([
                    str(photo.get("alt_description") or ""),
                    str(photo.get("description") or ""),
                    " ".join(
                        str(tag.get("title") or "")
                        for tag in tags
                    ),
                ]).lower()

                return sum(
                    1 for word in words
                    if re.search(
                        rf"\b{re.escape(word)}\b",
                        metadata
                    )
                )

            best = max(results, key=match_score)

            image_url = (
                best.get("urls", {}).get("regular")
                or best.get("urls", {}).get("small")
            )

            if not image_url or not image_url.startswith("https://"):
                continue

            user = best.get("user") or {}
            links = best.get("links") or {}

            return {
                "source": image_url,
                "photo_id": str(best.get("id", "")),
                "photographer": user.get("name") or "Unsplash photographer",
                "photographer_url": add_unsplash_tracking(
                    (user.get("links") or {}).get("html", "")
                ),
                "unsplash_url": add_unsplash_tracking(
                    links.get("html", "") or "https://unsplash.com"
                ),
                "download_location": links.get("download_location", ""),
            }

        except (requests.RequestException, ValueError, TypeError):
            continue

    return None


def track_unsplash_use(photo):
    if not photo or not UNSPLASH_ACCESS_KEY:
        return

    photo_id = photo.get("photo_id")
    download_location = photo.get("download_location")

    if not photo_id or not download_location:
        return

    tracked = st.session_state.setdefault(
        "unsplash_tracked_ids", set()
    )

    if photo_id in tracked:
        return

    try:
        response = requests.get(
            download_location,
            headers={
                "Authorization": f"Client-ID {UNSPLASH_ACCESS_KEY}",
                "Accept-Version": "v1",
            },
            timeout=5,
        )

        if response.ok:
            tracked.add(photo_id)

    except requests.RequestException:
        pass

def find_local_image(*names):
    """Find a matching car image inside images/cars."""

    if not IMAGES_DIR.exists():
        return None

    available = {}

    for file in IMAGES_DIR.iterdir():
        if (
            file.is_file()
            and file.suffix.lower() in IMAGE_EXTENSIONS
            and file.name.lower() != "default_car.png"
        ):
            available[normalize_key(file.stem)] = file

    for name in names:
        if name:
            match = available.get(normalize_key(name))
            if match:
                return match

    return None

def car_image_src(index):
    """
    Return image URL/data URI for the selected comparison car.
    """

    make = text(index, "brand")
    model = text(index, "name")

    model_name = f"{make} {model}".strip()

    # 1. Try local image first
    local = find_local_image(model_name, model)

    if local:
        try:
            return image_to_data_uri(
                str(local),
                local.stat().st_mtime
            )
        except Exception:
            pass

    # 2. Fetch image from existing Unsplash API
    online = find_online_car_image(
        model_name,
        UNSPLASH_ACCESS_KEY
    )

    if online:
        track_unsplash_use(online)
        return online["source"]

    # 3. Default image
    if DEFAULT_IMAGE.is_file():
        try:
            return image_to_data_uri(
                str(DEFAULT_IMAGE),
                DEFAULT_IMAGE.stat().st_mtime
            )
        except Exception:
            pass

    return ""

# ---------------------------------------------------------
# AI FAIR VALUE (existing verified ML price model, unchanged rules)
# ---------------------------------------------------------
@st.cache_resource
def load_price_model():
    model = joblib.load(MODEL_DIR / "gradient_boosting_price_model.pkl")
    features = joblib.load(MODEL_DIR / "price_model_features.pkl")
    return model, features


@st.cache_data(show_spinner=False)
def load_engineered(path_str, mtime):
    return pd.read_csv(path_str)


def same_value(a, b, numeric_field=False):
    if pd.isna(a) or pd.isna(b):
        return False
    if numeric_field:
        try:
            return bool(np.isclose(float(a), float(b), rtol=1e-5, atol=0.01))
        except (TypeError, ValueError):
            return False
    return str(a).strip().casefold() == str(b).strip().casefold()


def get_verified_price_insights(indices):
    """Predict only when a selected record can be matched to the engineered data."""
    engineered_path = DATA_DIR / "used_cars_feature_engineered.csv"
    if not engineered_path.exists():
        return {}, "The engineered dataset needed for AI estimates was not found."

    try:
        model, features = load_price_model()
        engineered = load_engineered(str(engineered_path), engineered_path.stat().st_mtime)
    except Exception:
        return {}, "AI price insights are temporarily unavailable."

    if not all(feature in engineered.columns for feature in features):
        return {}, "The engineered dataset is missing required model features."

    identity_checks = []
    for key in ("price", "name", "year", "km"):
        column = cols.get(key)
        if column and column in engineered.columns:
            identity_checks.append((column, key in ("price", "year", "km")))

    if not any(column == cols.get("price") for column, _ in identity_checks):
        return {}, "The listed-price column cannot be verified against the model data."

    insights = {}
    for index in indices:
        if index not in engineered.index or index not in df.index:
            continue
        raw_row = df.loc[index]
        engineered_row = engineered.loc[index]
        if isinstance(engineered_row, pd.DataFrame) or isinstance(raw_row, pd.DataFrame):
            continue
        if not all(
            same_value(raw_row[c], engineered_row[c], numeric_field=n)
            for c, n in identity_checks
        ):
            continue

        features_row = engineered.loc[[index], features].apply(pd.to_numeric, errors="coerce")
        if features_row.isna().any().any():
            continue
        try:
            predicted = float(model.predict(features_row)[0])
            listed = float(raw_row[cols["price"]])
        except Exception:
            continue
        if not (np.isfinite(predicted) and predicted > 0 and np.isfinite(listed) and listed > 0):
            continue

        diff = listed - predicted
        insights[index] = {
            "predicted": predicted,
            "listed": listed,
            "difference": diff,
            "difference_pct": diff / predicted * 100,
        }
    return insights, None


# ---------------------------------------------------------
# CALLBACKS (all state lives in st.session_state["cmp_pick"])
# ---------------------------------------------------------
def remove_cb(index):
    ss["cmp_pick"] = [i for i in ss["cmp_pick"] if i != index]


def add_cb(key):
    new = ss.get(key)
    ss[key] = None
    current = list(ss["cmp_pick"])
    if new is None or new in current or len(current) >= MAX_CARS:
        return  # duplicates and a 5th car are never allowed
    current.append(int(new))
    ss["cmp_pick"] = current


def replace_cb():
    target = ss.get("cmp_rep_target")
    new = ss.get("cmp_rep_with")
    ss["cmp_rep_target"] = None
    ss["cmp_rep_with"] = None
    current = list(ss["cmp_pick"])
    if target is None or new is None or target not in current or new in current:
        return
    current[current.index(target)] = int(new)
    ss["cmp_pick"] = current


def swap_cb():
    """Exchange the selected vehicles (two cars swap places; more cars reverse order)."""
    ss["cmp_pick"] = list(reversed(ss["cmp_pick"]))


def only_diff_cb():
    ss["cmp_only_differences"] = not ss.get("cmp_only_differences", False)


def reset_cb():
    ss["cmp_pick"] = []
    ss["cmp_show"] = False
    ss["cmp_adding"] = False
    ss["cmp_price_insights"] = {}


def go_cb():
    ss["cmp_show"] = True


def open_add_cb():
    ss["cmp_adding"] = True


def close_add_cb():
    ss["cmp_adding"] = False


# ---------------------------------------------------------
# SEARCH POOL (filters live in the car picker panel below)
# ---------------------------------------------------------
pool = df
brand_col = cols.get("brand")
name_col = cols.get("name")

chosen_brands = ss.get("cmp_brand", []) or []
search_text = (ss.get("cmp_search", "") or "").strip()

if brand_col and chosen_brands:
    pool = pool[pool[brand_col].astype(str).isin(chosen_brands)]
if name_col and search_text:
    pool = pool[pool[name_col].astype(str).str.contains(search_text, case=False, regex=False)]
if name_col:
    pool = pool.sort_values(name_col, key=lambda s: s.astype(str).str.lower(), kind="stable")

picked_set = set(picks)
matching = [i for i in pool.index if i not in picked_set]
options = matching[:MAX_OPTIONS]

# AI fair value for the selected cars (automatic, verified records only)
insights, ai_problem = get_verified_price_insights(picks) if picks else ({}, None)

only_differences = bool(ss.get("cmp_only_differences", False))


# ---------------------------------------------------------
# SPEC ROWS + DIFFERENCE CHIPS
# ---------------------------------------------------------
def formatted(index, key, kind):
    if kind == "text":
        value = text(index, key)
        return pretty(value) if value else "Not available"
    if kind == "risk":
        value = num(index, key)
        if value is not None:
            return f"{value:g}"
        value = text(index, key)
        return pretty(value) if value else "Not available"
    value = num(index, key)
    if value is None:
        return "Not available"
    if kind in ("price", "money"):
        return inr_full(value)
    if kind == "year":
        return str(int(value))
    if kind == "km":
        return f"{int(value):,} km"
    return ordinal_owner(value)


def best_cars(key, rule):
    values = {i: num(i, key) for i in picks if num(i, key) is not None}
    if len(values) < 2:
        return []
    target = min(values.values()) if rule == "min" else max(values.values())
    winners = [i for i, v in values.items() if v == target]
    return [] if len(winners) == len(values) else winners


def advantage(index, key, rule):
    """How far this car is ahead of the next-best selected car (None if not strictly best)."""
    values = {i: num(i, key) for i in picks if num(i, key) is not None}
    if len(values) < 2 or index not in values:
        return None
    best = max(values.values()) if rule == "max" else min(values.values())
    if values[index] != best:
        return None
    others = [v for i, v in values.items() if i != index]
    next_best = max(others) if rule == "max" else min(others)
    gap = abs(best - next_best)
    return gap if gap > 0 else None


def chip(label, css=""):
    return f'<span class="cmpx-chip {css}">{esc(label)}</span>'


def difference_chip(index, key):
    if key == "price":
        gap = advantage(index, "price", "min")
        return chip(f"🟢 {inr_full(gap)} Cheaper") if gap else ""
    if key == "year":
        gap = advantage(index, "year", "max")
        if gap:
            years = int(round(gap))
            return chip(f"🟢 {years} Year{'s' if years != 1 else ''} Newer")
        return ""
    if key == "km":
        gap = advantage(index, "km", "min")
        return chip(f"🟢 {int(round(gap)):,} km Lower") if gap else ""
    return ""


# Rows shown inside each card (same order as the approved design)
CARD_FIELDS = [
    ("Manufacturing Year", "year", "year"),
    ("Kilometres Driven", "km", "km"),
    ("Fuel Type", "fuel", "text"),
    ("Transmission", "transmission", "text"),
    ("Body Type", "body", "text"),
    ("Ownership", "owners", "owner"),
    ("Maintenance Risk", "risk", "risk"),
    ("Est. 3-Year Resale", "resale", "money"),
]


def visible_card_fields():
    rows = []
    for label, key, kind in CARD_FIELDS:
        if not cols.get(key):
            continue
        shown = [formatted(i, key, kind) for i in picks]
        if all(value == "Not available" for value in shown):
            continue
        if only_differences and len(picks) >= 2 and len(set(shown)) <= 1:
            continue
        rows.append((label, key, kind))
    return rows


def deal_badge_html(index):
    item = insights.get(index)
    if not item:
        return ""
    gap = abs(item["difference"])
    pct = item["difference_pct"]
    if pct <= -DEAL_THRESHOLD_PCT:
        return f'<div class="cmpx-deal good">★ GREAT DEAL — <b>{esc(inr_full(gap))} Below Market</b></div>'
    if pct >= DEAL_THRESHOLD_PCT:
        return f'<div class="cmpx-deal bad">⚠️ OVERPRICED — {esc(inr_full(gap))} Above Market</div>'
    return f'<div class="cmpx-deal fair">✓ FAIR PRICE — within {DEAL_THRESHOLD_PCT:g}% of model estimate</div>'

def card_top_html(index):
    src = car_image_src(index)
    image = (
        f'<img src="{src}" alt="{esc(vehicle_title(index))}">'
        if src
        else '<div class="cmpx-noimg">🚘</div>'
    )
    city = text(index, "city")
    location = f'<div class="cmpx-loc">Listed in {esc(pretty(city))}</div>' if city else ""
    fair = insights.get(index)
    fair_text = inr_full(fair["predicted"]) if fair else "Not available"
    return "".join(
        [
            f'<div class="cmpx-img">{image}</div>',
            '<div class="cmpx-body">',
            f'<div class="cmpx-name">{esc(full_title(index))}</div>',
            location,
            '<div class="cmpx-lbl">LISTED ASKING PRICE</div>',
            f'<div class="cmpx-price">{esc(inr_full(num(index, "price")))}{difference_chip(index, "price")}</div>',
            f'<div class="cmpx-fair">AI Fair Value: {esc(fair_text)}</div>',
            deal_badge_html(index),
            "</div>",
        ]
    )


def card_spec_html(index, rows):
    if not rows:
        return '<div class="cmpx-specwrap"><div class="cmpx-sh">SPECIFICATION BREAKDOWN</div><div class="cmpx-row"><span>No differing specifications</span></div></div>'
    body = "".join(
        f'<div class="cmpx-row"><span>{esc(label)}</span>'
        f'<span><b>{esc(formatted(index, key, kind))}</b>{difference_chip(index, key)}</span></div>'
        for label, key, kind in rows
    )
    return f'<div class="cmpx-specwrap"><div class="cmpx-sh">SPECIFICATION BREAKDOWN</div>{body}</div>'


# ---------------------------------------------------------
# HEADER
# ---------------------------------------------------------
with st.container(key="cmp_back"):
    if st.button("← Back to Browse Cars", key="cmp_back_button"):
        go_to_page(BROWSE_PAGES, "The Browse Cars page was not found.")

st.markdown(
    '<div class="cmpx-head"><h1>Compare Cars</h1>'
    "<p>Find the best choice for your needs — side-by-side vehicle comparison with "
    "dataset records and AI price intelligence.</p></div>",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------
# SELECTED-COUNT BAR  (Swap Cars | Only Differences | Clear)
# ---------------------------------------------------------
with st.container(key="cmpx_bar"):
    bar_count, bar_swap, bar_only, bar_clear = st.columns(
        [2.6, 1, 1.35, 0.9], vertical_alignment="center"
    )
    with bar_count:
        plural = "" if len(picks) == 1 else "s"
        st.markdown(
            f'<div class="cmpx-count">⚖️ {len(picks)} Vehicle{plural} Selected '
            f"<small>(Max {MAX_CARS})</small></div>",
            unsafe_allow_html=True,
        )
    with bar_swap:
        with st.container(key="cmp_swap"):
            st.button(
                "⇄ Swap Cars",
                key="cmp_swap_button",
                on_click=swap_cb,
                disabled=len(picks) < 2,
                use_container_width=True,
            )
    with bar_only:
        with st.container(key="cmp_only"):
            st.button(
                "✓ Only Differences",
                key="cmp_only_button",
                on_click=only_diff_cb,
                type="primary" if only_differences else "secondary",
                disabled=len(picks) < 2,
                use_container_width=True,
            )
    with bar_clear:
        with st.container(key="cmp_clear"):
            st.button(
                "🗑️ Clear",
                key="cmp_clear_button",
                on_click=reset_cb,
                disabled=not picks,
                use_container_width=True,
            )

# ---------------------------------------------------------
# COMPARISON CARDS WITH "VS" BADGE
# ---------------------------------------------------------
rows_for_cards = visible_card_fields() if picks else []

slots = list(picks) + [None] * max(0, 2 - len(picks))
show_vs = len(slots) == 2
weights = []
for number in range(len(slots)):
    if number and show_vs:
        weights.append(0.14)
    weights.append(1)

card_columns = st.columns(weights, vertical_alignment="top")
slot_columns = card_columns[0::2] if show_vs else card_columns

if show_vs:
    with card_columns[1]:
        st.markdown('<div class="cmpx-vs"><span>VS</span></div>', unsafe_allow_html=True)

for position, (column, index) in enumerate(zip(slot_columns, slots)):
    with column:
        if index is not None:
            with st.container(key=f"cmpx_card_{position}"):
                head_left, head_right = st.columns([2, 1.3], vertical_alignment="center")
                with head_left:
                    st.markdown(
                        f'<div class="cmpx-carno">CAR {position + 1}</div>',
                        unsafe_allow_html=True,
                    )
                with head_right:
                    with st.container(key=f"cmp_remove_{index}"):
                        st.button(
                            "✕ Remove",
                            key=f"cmp_remove_button_{index}",
                            on_click=remove_cb,
                            args=(index,),
                        )
                st.markdown(card_top_html(index), unsafe_allow_html=True)
                st.markdown(card_spec_html(index, rows_for_cards), unsafe_allow_html=True)
                
                with st.container(key=f"cmp_val_{index}"):
                    if st.button(
                        "View Full Valuation & SHAP →",
                        key=f"cmp_val_button_{index}",
                        use_container_width=True,
                    ):
                        ss["selected_car_record"] = int(index)
                        go_to_page(VALUATION_PAGES, "The valuation page was not found.")

                with st.container(key=f"cmp_maint_{index}"):
                    if st.button(
                        "Check Pre-Purchase Maintenance →",
                        key=f"cmp_maint_button_{index}",
                        use_container_width=True,
                    ):
                        ss["selected_car_record"] = int(index)
                        go_to_page(MAINTENANCE_PAGES, "The maintenance page was not found.")

                # Define city before creating the Map button
                car_city = text(index, "city").strip()

                with st.container(key=f"cmp_map_{index}"):
                    if st.button(
                        "Find Nearby Dealers →",
                        key=f"cmp_map_button_{index}",
                        use_container_width=True,
                        disabled=not bool(car_city),
                        help=(
                            "Find dealers near this car's recorded city."
                            if car_city
                            else "Location is unavailable for this car."
                        ),
                    ):
                        ss["selected_car_record"] = int(index)

                        ss["map_context"] = {
                            "purpose": "find",
                            "sub": "dealer",
                            "city": car_city,
                            "selected_car_record": int(index),
                            "selected_car_name": full_title(index),
                        }

                        st.switch_page("pages/map_view.py")

                if not car_city:
                    st.caption(
                        "Dealer search unavailable: this car has no recorded city."
                    )

        else:
            st.markdown(
                '<div class="cmpx-empty">'
                '<div class="cmpx-plus">＋</div>'
                '<div class="cmpx-name">Add a car to compare</div>'
                "</div>",
                unsafe_allow_html=True,
            )
            st.selectbox(
                "Add a car",
                options,
                index=None,
                key=f"cmp_slot_{position}",
                format_func=vehicle_label,
                placeholder="Search and add a car…",
                label_visibility="collapsed",
                on_change=add_cb,
                args=(f"cmp_slot_{position}",),
            )

# ---------------------------------------------------------
# COMPARE NOW
# ---------------------------------------------------------
with st.container(key="cmpx_go"):
    st.button(
        "Compare Now →",
        key="cmp_go_button",
        on_click=go_cb,
        disabled=len(picks) < 2,
    )
if ss.get("cmp_show") and len(picks) >= 2:
    st.markdown(
        f"""
        <div class="cmpx-compare-active">
            <strong>✓ Comparison Ready — {len(picks)} Cars Compared</strong>
            <p>Your selected cars have been compared. Explore the specification
            breakdown, price differences and AI best-value recommendation below.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

if len(picks) < 2:
    st.markdown(
        '<div class="cmpx-note">Select at least two cars to compare. '
        "Cars chosen on Browse Cars appear here automatically.</div>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------
# AI BEST-VALUE RECOMMENDATION (built only from real data and model output)
# ---------------------------------------------------------
def best_value_panel():
    valid = {i: insights[i] for i in picks if i in insights}
    heading = "<h3>🏆 AI BEST-VALUE RECOMMENDATION</h3>"

    if len(valid) < 2:
        reason = ai_problem or (
            "Fewer than two of the selected cars have a verified ML fair-value estimate, "
            "so a best-value ranking would not be reliable."
        )
        return (
            f'<div class="cmpx-rec">{heading}'
            f'<div class="cmpx-top">Recommendation not available</div>'
            f'<div class="cmpx-verdict">{esc(reason)} Use “Find your best match” after '
            "Compare Now to rank the selected cars by price, year or kilometres.</div></div>"
        )

    best = min(valid, key=lambda i: valid[i]["difference_pct"])
    item = valid[best]
    reasons = []

    if item["difference"] < 0:
        reasons.append(
            f"<b>Market position:</b> listed {esc(inr_full(abs(item['difference'])))} below the "
            "machine-learning fair value estimate."
        )
    elif item["difference"] > 0:
        reasons.append(
            f"<b>Closest to fair value:</b> listed {esc(inr_full(item['difference']))} above the "
            "model estimate, the smallest gap among the cars with verified estimates."
        )
    else:
        reasons.append("<b>Market position:</b> listed at the model fair value estimate.")

    km_gap = advantage(best, "km", "min")
    if km_gap:
        reasons.append(
            f"<b>Lower kilometres:</b> {int(round(km_gap)):,} km fewer than the next-lowest selected car."
        )
    year_gap = advantage(best, "year", "max")
    if year_gap:
        years = int(round(year_gap))
        reasons.append(
            f"<b>Newer model:</b> {years} year{'s' if years != 1 else ''} newer than the next-newest selected car."
        )
    price_gap = advantage(best, "price", "min")
    if price_gap:
        reasons.append(
            f"<b>Lowest asking price:</b> {esc(inr_full(price_gap))} cheaper than the next-cheapest selected car."
        )

    verdict = ""
    cheapest = min(picks, key=lambda i: num(i, "price") if num(i, "price") is not None else float("inf"))
    if cheapest != best and num(cheapest, "price") is not None and num(best, "price") is not None:
        price_diff = num(best, "price") - num(cheapest, "price")
        if price_diff > 0:
            verdict = (
                f"Although {esc(full_title(cheapest))} has a {esc(inr_full(price_diff))} lower asking price, "
            )
            other = valid.get(cheapest)
            if other and other["difference"] > 0:
                verdict += (
                    f"it is listed {esc(inr_full(other['difference']))} above its model estimate, while "
                    f"{esc(full_title(best))} sits closer to its own."
                )
            elif other:
                verdict += (
                    f"{esc(full_title(best))} has the better listed-price-to-estimate position "
                    f"({abs(item['difference_pct']):.1f}% vs {abs(other['difference_pct']):.1f}% "
                    f"{'below' if other['difference'] < 0 else 'from'} the estimate)."
                )
            else:
                verdict += f"{esc(full_title(best))} is the better value on the model’s estimate."
    if not verdict:
        verdict = (
            f"{esc(full_title(best))} has the best listed-price-to-estimate position among the "
            "selected cars with verified estimates."
        )

    skipped = len(picks) - len(valid)
    skipped_note = (
        f" {skipped} selected car{'s were' if skipped != 1 else ' was'} left out because no verified estimate exists."
        if skipped
        else ""
    )
    return (
        f'<div class="cmpx-rec">{heading}'
        f'<div class="cmpx-top">Top Recommendation: {esc(full_title(best))}</div>'
        '<div style="margin-bottom:6px;font-size:15px;color:#fff;">Why this car is the smarter purchase:</div>'
        f'<ul>{"".join(f"<li>{r}</li>" for r in reasons)}</ul>'
        f'<div class="cmpx-verdict"><b>Verdict:</b> {verdict}</div>'
        '<div class="cmpx-fine">Best value = the largest gap in the buyer’s favour between listed price and the '
        "ML estimate. It does not include condition, service history or inspection."
        f"{esc(skipped_note)}</div></div>"
    )


if len(picks) >= 2:
    st.markdown(best_value_panel(), unsafe_allow_html=True)

# ---------------------------------------------------------
# ADD A CAR (max 4)
# ---------------------------------------------------------
can_add = len(picks) < MAX_CARS
with st.container(key="cmp_add_open"):
    st.button(
        f"＋ Add a {ordinal(len(picks) + 1)} Car to Compare (Max {MAX_CARS})"
        if can_add
        else f"Maximum of {MAX_CARS} cars selected",
        key="cmp_add_open_button",
        on_click=open_add_cb,
        disabled=not can_add,
    )

if ss.get("cmp_adding") or len(picks) < 2:
    with st.container(border=True):
        st.markdown("**Find, add or replace cars**")
        f1, f2 = st.columns(2)
        with f1:
            if brand_col:
                brands = sorted(df[brand_col].dropna().astype(str).unique())
                st.multiselect("Filter by brand", brands, key="cmp_brand")
        with f2:
            if name_col:
                st.text_input(
                    "Search car name or model",
                    placeholder="e.g. Swift",
                    key="cmp_search",
                )

        if not matching:
            st.caption("No cars match. Change your search or clear the brand filter.")
        elif len(matching) > MAX_OPTIONS:
            st.caption(
                f"{len(matching):,} cars match. Showing the first {MAX_OPTIONS}; "
                "use the brand filter or search to narrow the list."
            )

        if can_add and len(picks) >= 2:
            st.selectbox(
                f"Add the {ordinal(len(picks) + 1)} car",
                options,
                index=None,
                key="cmp_add_extra",
                format_func=vehicle_label,
                placeholder="Search and add a car…",
                on_change=add_cb,
                args=("cmp_add_extra",),
            )

        if picks:
            r1, r2 = st.columns(2)
            with r1:
                st.selectbox(
                    "Replace this car…",
                    picks,
                    index=None,
                    key="cmp_rep_target",
                    format_func=full_title,
                    placeholder="Choose a selected car",
                )
            with r2:
                st.selectbox(
                    "…with",
                    options,
                    index=None,
                    key="cmp_rep_with",
                    format_func=vehicle_label,
                    placeholder="Choose a replacement",
                    on_change=replace_cb,
                )

        if len(picks) >= 2:
            st.button("Done", key="cmp_add_close_button", on_click=close_add_cb)

# ---------------------------------------------------------
# DETAILED COMPARISON (shown after "Compare Now")
# ---------------------------------------------------------
if ss["cmp_show"] and len(picks) >= 2:
    FIELDS = [
        ("Price", "price", "price", "min"),
        ("Manufacturing year", "year", "year", "max"),
        ("Kilometres driven", "km", "km", "min"),
        ("Ownership", "owners", "owner", "min"),
        ("Fuel type", "fuel", "text", None),
        ("Transmission", "transmission", "text", None),
        ("Body type", "body", "text", None),
        ("Brand", "brand", "text", None),
        ("Variant", "variant", "text", None),
        ("City", "city", "text", None),
        ("Maintenance risk", "risk", "risk", None),
        ("Est. 3-year resale", "resale", "money", None),
    ]

    st.markdown('<div class="cmpx-sec">Quick comparison summary</div>', unsafe_allow_html=True)

    def pill(title, key, rule, show):
        winners = best_cars(key, rule)
        if not winners:
            body = "No difference or not enough data"
        else:
            body = " / ".join(f"{vehicle_title(i)} ({show(num(i, key))})" for i in winners)
        return f'<div class="cmpx-pill"><small>{esc(title)}</small><b>{esc(body)}</b></div>'

    pills = [
        pill("Best price", "price", "min", inr_full),
        pill("Newest car", "year", "max", lambda v: str(int(v))),
        pill("Lowest kilometres", "km", "min", lambda v: f"{int(v):,} km"),
    ]
    st.markdown(f'<div class="cmpx-pills">{"".join(pills)}</div>', unsafe_allow_html=True)

    price_values = [num(i, "price") for i in picks if num(i, "price") is not None]
    if len(price_values) >= 2 and max(price_values) > min(price_values):
        gap = (max(price_values) / min(price_values) - 1) * 100
        st.caption(
            f"The highest-priced selected car costs {gap:.0f}% more than the "
            "lowest-priced selected car."
        )

    st.markdown('<div class="cmpx-sec">Specifications side by side</div>', unsafe_allow_html=True)
    st.caption(
        "Showing only differences — use the “Only Differences” button above to show all rows."
        if only_differences
        else "Showing all specifications — use the “Only Differences” button above to hide matching rows."
    )

    header = "".join(
        f"<th>{esc(vehicle_title(i))}"
        + (f"<small>{int(num(i, 'year'))}</small>" if num(i, "year") is not None else "")
        + "</th>"
        for i in picks
    )
    body_rows = []

    for label, key, kind, rule in FIELDS:
        if not cols.get(key):
            continue
        shown = [formatted(i, key, kind) for i in picks]
        if all(value == "Not available" for value in shown):
            continue
        differs = len(set(shown)) > 1
        if only_differences and not differs:
            continue
        winners = set(best_cars(key, rule)) if rule else set()
        cells = "".join(
            f"<td>{esc(value)}"
            + ('<span class="cmpx-best">Best</span>' if index in winners else "")
            + "</td>"
            for index, value in zip(picks, shown)
        )
        css = ' class="cmpx-diff"' if differs else ""
        body_rows.append(f"<tr{css}><td>{esc(label)}</td>{cells}</tr>")

    if body_rows:
        st.markdown(
            '<div class="cmpx-tablewrap"><table class="cmpx-table">'
            f"<thead><tr><th>Feature</th>{header}</tr></thead>"
            f'<tbody>{"".join(body_rows)}</tbody></table></div>',
            unsafe_allow_html=True,
        )
        st.caption(
            "Shaded rows differ between the selected cars. A gold “Best” tag marks the "
            "lowest price, newest year, lowest kilometres or fewest owners."
        )
    else:
        st.info("No differing values were found for the available comparison fields.")

    # -----------------------------------------------------
    # PRIORITY MATCH (existing logic, transparent rules)
    # -----------------------------------------------------
    st.markdown('<div class="cmpx-sec">Find your best match</div>', unsafe_allow_html=True)

    priority = st.radio(
        "What matters most?",
        ["Lowest price", "Newest car", "Lowest kilometres", "AI price insight"],
        horizontal=True,
        key="cmp_priority",
    )

    winner = None
    recommendation = ""
    selected = df.loc[picks]

    if priority == "Lowest price":
        winner = selected[cols["price"]].idxmin()
        recommendation = (
            f"{vehicle_title(winner)} has the lowest listed price: "
            f"{inr_full(num(winner, 'price'))}."
        )
    elif priority == "Newest car":
        if cols.get("year") and selected[cols["year"]].notna().any():
            winner = selected[cols["year"]].dropna().idxmax()
            recommendation = (
                f"{vehicle_title(winner)} has the newest recorded manufacturing "
                f"year: {int(num(winner, 'year'))}."
            )
        else:
            recommendation = "Manufacturing-year information is unavailable."
    elif priority == "Lowest kilometres":
        if cols.get("km") and selected[cols["km"]].notna().any():
            winner = selected[cols["km"]].dropna().idxmin()
            recommendation = (
                f"{vehicle_title(winner)} has the lowest recorded odometer "
                f"reading: {int(num(winner, 'km')):,} km."
            )
        else:
            recommendation = "Kilometres-driven information is unavailable."
    else:  # AI price insight
        price_insights = {i: v for i, v in insights.items() if i in picks}
        if price_insights:
            winner = min(price_insights, key=lambda i: price_insights[i]["difference_pct"])
            gap_item = price_insights[winner]
            if gap_item["difference_pct"] < 0:
                recommendation = (
                    f"{vehicle_title(winner)} is listed {abs(gap_item['difference_pct']):.1f}% "
                    "below the model estimate. Check the car's condition and history "
                    "before deciding."
                )
            elif gap_item["difference_pct"] > 0:
                recommendation = (
                    f"{vehicle_title(winner)} has the smallest gap to the model estimate "
                    f"among the selected cars, at {gap_item['difference_pct']:.1f}% above it."
                )
            else:
                recommendation = f"{vehicle_title(winner)} is listed at the model estimate."
        else:
            recommendation = ai_problem or (
                "No verified AI estimates are available for the selected cars, so a "
                "recommendation cannot be made."
            )

    if winner is not None:
        st.markdown(
            f'<div class="cmpx-winner"><b>Your priority match: {esc(vehicle_title(winner))}</b>'
            f"<div>{esc(recommendation)}</div></div>",
            unsafe_allow_html=True,
        )
    else:
        st.info(recommendation)

    st.caption(
        "Comparisons use historical dataset records and listed prices. They are not "
        "live listings, vehicle inspections or guaranteed valuations."
    )

footer()