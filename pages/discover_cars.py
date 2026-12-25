"""
AI-AutoInsight | Browse Cars page
File: pages/discover_cars.py

Depends only on helpers already used by the existing page:
  database.data_loader : load_dataset, numeric, resolve_columns
  database.nebula      : empty_state, footer, inject_theme, require_login, top_nav
"""

import base64
import html
import io
import mimetypes
import os
import re
import sys
from pathlib import Path

import pandas as pd
import requests
import streamlit as st
from dotenv import load_dotenv
from database.nebula import footer

# =========================================================
# PATHS AND ENVIRONMENT
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

load_dotenv(PROJECT_ROOT / ".env")

UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

CAR_IMAGES_DIR = PROJECT_ROOT / "images" / "cars"
DEFAULT_CAR_IMAGE = CAR_IMAGES_DIR / "default_car.png"
IMAGE_EXTENSIONS = (".webp", ".jpg", ".jpeg", ".png")

from database.data_loader import load_dataset, numeric, resolve_columns
from database.nebula import (
    empty_state,
    footer,
    inject_theme,
    require_login,
    top_nav,
)

# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Browse Cars | AI-AutoInsight",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded",
)

top_nav(active="Used Cars")
inject_theme()
require_login()

MAX_COMPARE = 3
PAGE_SIZE = 9
LAKH = 100000
ANY = "__any__"
FEATURED_BRANDS = ("Tata", "Hyundai", "Maruti Suzuki", "Mahindra")
SORT_OPTIONS = [
    "Recommended",
    "Price: Low to High",
    "Price: High to Low",
    "Newest First",
    "Lowest Kilometres",
]
OWNER_WORDS = {1: "First Owner", 2: "Second Owner", 3: "Third Owner", 4: "Fourth Owner"}

# =========================================================
# CSS (Forest Green #064E43, Champagne Gold #D9BC82, ivory)
# =========================================================

PAGE_CSS = """
<style>
/* AI-AutoInsight - Brand Checkbox Styling */
.st-key-aai-filters .st-emotion-cache-xjxhw3 {
    background-color: #064E43 !important;
    border-color: #064E43 !important;
    border-radius: 4px !important;
}

/* Checkbox tick mark */
.st-key-aai-filters .st-emotion-cache-xjxhw3 svg {
    color: #FFFFFF !important;
    fill: #FFFFFF !important;
}

.stApp { background: #F8F6F0; }
.block-container { max-width: 1500px; padding-top: 1.2rem; }

/* ---------- toolbar ---------- */
.st-key-aai-toolbar input {
    height: 44px; border-radius: 12px; background: #fff;
    border: 1px solid #E3DFD2; color: #18332E;
}
.st-key-aai-toolbar input:focus { border-color: #064E43; }
.st-key-aai-wishlist button, .st-key-aai-wishlist-on button {
    height: 44px; border-radius: 12px; font-weight: 600;
    border: 1.5px solid #064E43; color: #064E43; background: #fff;
}
.st-key-aai-wishlist-on button { background: #064E43; color: #fff; }

/* ---------- filter panel ---------- */


/* =========================================
   FILTER PANEL — CLEAN NEBULA DRIVE DESIGN
========================================= */

.st-key-aai-filters {
    background: #FFFFFF !important;
    border: 1px solid #E5E7DF !important;
    border-radius: 18px !important;
    padding: 18px 18px 24px !important;
    box-shadow: 0 5px 20px rgba(6, 78, 67, 0.06) !important;
}

/* Filter panel internal spacing */
.st-key-aai-filters [data-testid="stVerticalBlock"] {
    gap: 0.65rem !important;
}

/* Filter heading */
.st-key-aai-filters .aai-panel-title {
    color: #18332E !important;
    font-size: 17px !important;
    font-weight: 700 !important;
    padding: 5px 0 12px !important;
}


/* =========================================
   CLEAR ALL — COMPACT PROFESSIONAL BUTTON
========================================= */

.st-key-aai-clear-all {
    width: 100% !important;
}

.st-key-aai-clear-all button {
    width: 100% !important;
    min-width: 85px !important;
    height: 40px !important;
    min-height: 40px !important;
    padding: 0 10px !important;

    white-space: nowrap !important;
    word-break: keep-all !important;

    background: #064E43 !important;
    color: #FFFFFF !important;

    border: 1px solid #064E43 !important;
    border-radius: 9px !important;

    font-size: 13px !important;
    font-weight: 600 !important;
    line-height: 1 !important;

    box-shadow: none !important;
}

.st-key-aai-clear-all button:hover {
    background: #087A65 !important;
    border-color: #087A65 !important;
    color: #FFFFFF !important;
}


/* Individual filter headings */
.st-key-aai-filters .aai-flabel {
    color: #18332E !important;
    font-size: 15px !important;
    font-weight: 700 !important;
    margin: 15px 0 10px !important;
    padding-bottom: 5px !important;
}


/* =========================================
   NEBULA DRIVE — CHECKBOX THEME
========================================= */

.st-key-aai-filters [data-testid="stCheckbox"] {
    background: transparent !important;
}

.st-key-aai-filters [data-testid="stCheckbox"] label {
    color: #263A35 !important;
}

.st-key-aai-filters [data-testid="stCheckbox"] label p {
    color: #263A35 !important;
}

/* Streamlit checkbox visual */
.st-key-aai-filters [data-testid="stCheckbox"] [role="checkbox"] {
    background-color: #FFFFFF !important;
    border: 1.5px solid #A9BDB0 !important;
    border-radius: 5px !important;
    box-shadow: none !important;
}

/* Checked checkbox */
.st-key-aai-filters [data-testid="stCheckbox"] [role="checkbox"][aria-checked="true"] {
    background-color: #064E43 !important;
    border-color: #064E43 !important;
}

/* Checkbox tick */
.st-key-aai-filters [data-testid="stCheckbox"] [role="checkbox"] svg {
    color: #FFFFFF !important;
    fill: #FFFFFF !important;
}


/* =========================================
   BODY / FUEL / TRANSMISSION — PILLS
========================================= */

/* Target the actual pill container */
.st-key-aai-filters [data-testid="stPills"] {
    gap: 8px !important;
}

/* Individual pill */
.st-key-aai-filters [data-testid="stPills"] [role="radio"] {
    background: #FFFFFF !important;
    color: #263A35 !important;
    border: 1px solid #C9D8CF !important;
    border-radius: 9px !important;
    box-shadow: none !important;
}

/* Pill text */
.st-key-aai-filters [data-testid="stPills"] [role="radio"] * {
    color: #263A35 !important;
}

/* Selected pill */
.st-key-aai-filters [data-testid="stPills"] [role="radio"][aria-checked="true"] {
    background: #064E43 !important;
    border-color: #064E43 !important;
    color: #FFFFFF !important;
}

/* Selected pill text */
.st-key-aai-filters [data-testid="stPills"] [role="radio"][aria-checked="true"] * {
    color: #FFFFFF !important;
}

/* =========================================
   FILTER DROPDOWN TEXT
========================================= */

.st-key-aai-filters [data-baseweb="select"] {
    color: #18332E !important;
}

.st-key-aai-filters [data-baseweb="select"] > div {
    background: #FFFFFF !important;
    border-color: #D8E1DA !important;
}


/* Apply Filters button */
.st-key-aai-filters [data-testid="stFormSubmitButton"] button {
    background: #064E43 !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 11px !important;
    min-height: 44px !important;
    font-weight: 600 !important;
}

/* Space between filter panel and car listing */
.st-key-aai-filters {
    margin-right: 5px !important;
}



/* ---------- heading ---------- */
.aai-title { font-size: 32px; font-weight: 800; color: #18332E; line-height: 1.15; }
.aai-count { font-size: 17px; color: #18332E; margin-top: 6px; }
.aai-count b { color: #064E43; }
.aai-sortlabel { font-size: 14px; color: #44514D; text-align: right; }

/* ---------- chips ---------- */
.st-key-aai-chips button {
    background: #E3EEE6; color: #064E43; border: 1px solid #CFE0D3;
    border-radius: 999px; height: 36px; padding: 0 14px;
    font-size: 14px; font-weight: 600; white-space: nowrap;
}
.st-key-aai-chips button:hover { background: #D5E7DA; border-color: #064E43; }


/* ---------- cards ---------- */
[class*="st-key-aai-card-"] {
    background: #fff;
    border: 1px solid #E8E4D8;
    border-radius: 16px;
    padding: 10px;
    position: relative;
    box-shadow: 0 4px 16px rgba(6,78,67,.07);
    box-sizing: border-box;
    min-width: 0;
    overflow: hidden;
}

[class*="st-key-aai-card-"] *,
[class*="st-key-aai-card-"] *::before,
[class*="st-key-aai-card-"] *::after {
    box-sizing: border-box;
}

.aai-img {
    position: relative;
    width: 100%;
    height: 180px;
    border-radius: 12px;
    overflow: hidden;
    background: #EEF0EA;
}

.aai-img img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}

.aai-noimg {
    width: 100%;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 42px;
    color: #9AA89F;
}

.aai-badges {
    position: absolute;
    top: 10px;
    left: 10px;
    display: flex;
    gap: 6px;
}

.aai-badge {
    background: rgba(255,255,255,.94);
    color: #064E43;
    font-size: 12px;
    font-weight: 600;
    padding: 4px 10px;
    border-radius: 999px;
}

.aai-badge.cert { background: #E6F0E4; }

.aai-name {
    font-size: 18px;
    font-weight: 700;
    color: #18332E;
    margin: 12px 4px 2px;
    overflow-wrap: anywhere;
}

.aai-specs {
    font-size: 13px;
    color: #56635F;
    margin: 0 4px 6px;
    overflow-wrap: anywhere;
}

.aai-price {
    font-size: 24px;
    font-weight: 800;
    color: #064E43;
    margin: 0 4px 10px;
    overflow-wrap: anywhere;
}

.aai-credit {
    font-size: 10px;
    color: #8A938F;
    margin: 6px 4px 0;
}

.aai-credit a { color: #8A938F; }


/* ---------- wishlist heart ---------- */
[class*="st-key-aai-heart-"] {
    position: absolute;
    top: 16px;
    right: 16px;
    z-index: 5;
    width: 36px !important;
}

[class*="st-key-aai-heart-"] button {
    width: 34px !important;
    height: 34px !important;
    min-height: 34px !important;
    padding: 0 !important;
    border-radius: 50% !important;
    background: #fff !important;
    border: none !important;
    color: #064E43 !important;
    font-size: 18px !important;
    box-shadow: 0 1px 6px rgba(0,0,0,.18) !important;
}

[class*="st-key-aai-heart-"] button {
    font-family: Arial, sans-serif !important;
    font-size: 20px !important;
    font-weight: 400 !important;
    border-radius: 50% !important;
} 
[class*="st-key-aai-heart-on-"] button {
    color: #C0392B !important;
}


[class*="st-key-aai-heart-on-"] button {
    color: #C0392B !important;
}

[class*="st-key-aai-card-"] [data-testid="stHorizontalBlock"] {
    display: flex;
    flex-wrap: nowrap !important;
    gap: 8px;
    width: 100%;
}

[class*="st-key-aai-card-"] [data-testid="stColumn"] {
    min-width: 0 !important;
    flex: 1 1 0 !important;
    width: 0 !important;
}

[class*="st-key-aai-card-"] button {
    width: 100% !important;
    max-width: 100% !important;
    min-width: 0 !important;
    box-sizing: border-box !important;
    border-radius: 10px !important;
    min-height: 44px !important;
    height: 44px !important;
    padding: 0 4px !important;
    font-size: 12px !important;
    font-weight: 600 !important;
    white-space: nowrap !important;
}

[class*="st-key-aai-cmp-on-"] button {
    background: #E3EEE6 !important;
}

[class*="st-key-aai-heart-"] [data-testid="stBaseButton-secondary"] {
    border: none;
}



/* ---------- pager ---------- */
.aai-page { text-align: center; color: #44514D; padding-top: 8px; }

/* ---------- floating comparison bar ---------- */
.st-key-aai-tray {
    position: fixed; bottom: 18px; right: 24px; z-index: 999;
    width: 400px; max-width: calc(100vw - 32px);
    background: #fff; border: 1px solid #D9BC82; border-radius: 14px;
    padding: 8px; box-shadow: 0 8px 28px rgba(6,78,67,.22);
}
.st-key-aai-tray-go button {
    background: #064E43; color: #fff; border: none; font-weight: 700; border-radius: 10px;
}

/* ---------- responsive grid ---------- */
@media (max-width: 1100px) and (min-width: 641px) {
    [class*="st-key-aai-row-"] [data-testid="stHorizontalBlock"] { flex-wrap: wrap; }
    [class*="st-key-aai-row-"] [data-testid="stColumn"] {
        min-width: calc(50% - 1rem) !important; flex: 1 1 calc(50% - 1rem) !important;
    }
}
@media (max-width: 640px) {
    [class*="st-key-aai-row-"] [data-testid="stColumn"] {
        min-width: 100% !important; flex: 1 1 100% !important;
    }
    .aai-title { font-size: 24px; }
    .st-key-aai-tray { right: 16px; left: 16px; width: auto; }
}
/* inner button columns must never wrap (placed last so it wins) */
[class*="st-key-aai-card-"] [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; }
[class*="st-key-aai-card-"] [data-testid="stColumn"] { min-width: 0 !important; flex: 1 1 0 !important; }
/* Brand checkbox - AI AutoInsight */
.st-key-aai-filters [data-testid="stCheckbox"] label > div[class*="e1e6q2zh4"] {
    border-radius: 4px !important;
}

/* Selected checkbox */
.st-key-aai-filters [data-testid="stCheckbox"] label > div[class*="e1e6q2zh4"][style],
.st-key-aai-filters [data-testid="stCheckbox"] label > div[class*="e1e6q2zh4"] {
    transition: background-color 0.15s ease, border-color 0.15s ease;
}

/* Green selected state */
.st-key-aai-filters [data-testid="stCheckbox"] label div[class*="xjxhw3"] {
    background-color: #064E43 !important;
    border-color: #064E43 !important;
}
/* Body Type and Fuel Type - Pill Styling */
.st-key-bf_body [data-testid="stPills"] button,
.st-key-bf_fuel [data-testid="stPills"] button {
    background-color: #FFFFFF !important;
    color: #064E43 !important;
    border: 1px solid #D9E3DF !important;
    border-radius: 20px !important;
    transition: all 0.2s ease-in-out !important;
}

/* Selected Pills */
.st-key-bf_body [data-testid="stPills"] button[aria-pressed="true"],
.st-key-bf_fuel [data-testid="stPills"] button[aria-pressed="true"] {
    background-color: #064E43 !important;
    color: #FFFFFF !important;
    border-color: #064E43 !important;
}

/* Pill Hover */
.st-key-bf_body [data-testid="stPills"] button:hover,
.st-key-bf_fuel [data-testid="stPills"] button:hover {
    border-color: #064E43 !important;
}
/* =====================================
   BODY TYPE & FUEL TYPE PILL DESIGN
===================================== */

/* Unselected pills */
.st-key-bf_body button,
.st-key-bf_fuel button {
    background: #FFFFFF !important;
    color: #064E43 !important;
    border: 1px solid #D9E3DF !important;
    border-radius: 20px !important;
    box-shadow: none !important;
    transition: all 0.2s ease !important;
}

/* Selected pills */
.st-key-bf_body button[aria-pressed="true"],
.st-key-bf_fuel button[aria-pressed="true"] {
    background: #064E43 !important;
    color: #FFFFFF !important;
    border: 1px solid #064E43 !important;
}

/* Hover effect */
.st-key-bf_body button:hover,
.st-key-bf_fuel button:hover {
    border-color: #064E43 !important;
    color: #064E43 !important;
}

/* Keep selected text white on hover */
.st-key-bf_body button[aria-pressed="true"]:hover,
.st-key-bf_fuel button[aria-pressed="true"]:hover {
    background: #043D35 !important;
    color: #FFFFFF !important;
    border-color: #043D35 !important;
}

/* =========================================
   TRANSMISSION — NEBULA DRIVE PILL STYLING
========================================= */

/* All transmission pills */
.st-key-bf_trans button {
    background: #FFFFFF !important;
    color: #064E43 !important;
    border: 1px solid #D9E3DF !important;
    border-radius: 20px !important;
    box-shadow: none !important;
    transition: all 0.2s ease-in-out !important;
}

/* Keep normal pill text green */
.st-key-bf_trans button p,
.st-key-bf_trans button span {
    color: #064E43 !important;
}

/* Selected transmission pill */
.st-key-bf_trans button[aria-pressed="true"],
.st-key-bf_trans button[aria-checked="true"],
.st-key-bf_trans button[aria-selected="true"],
.st-key-bf_trans button[data-selected="true"] {
    background: #064E43 !important;
    border: 1px solid #064E43 !important;
    color: #FFFFFF !important;
}

/* Selected pill text */
.st-key-bf_trans button[aria-pressed="true"] *,
.st-key-bf_trans button[aria-checked="true"] *,
.st-key-bf_trans button[aria-selected="true"] *,
.st-key-bf_trans button[data-selected="true"] * {
    color: #FFFFFF !important;
}

/* Hover */
.st-key-bf_trans button:hover {
    border-color: #064E43 !important;
}

/* Selected hover */
.st-key-bf_trans button[aria-pressed="true"]:hover,
.st-key-bf_trans button[aria-checked="true"]:hover {
    background: #043D35 !important;
    border-color: #043D35 !important;
    color: #FFFFFF !important;
}

/* ==========================================
   NEBULA DRIVE — FILTER INPUT THEME
   ========================================== */

/* Year, price, KM and other text/number inputs */
.st-key-aai-filters input,
.st-key-aai-filters [data-baseweb="input"] input {
    background-color: #FFFFFF !important;
    color: #064E43 !important;
    border: none !important;
    -webkit-text-fill-color: #064E43 !important;
}

/* Input containers */
.st-key-aai-filters [data-baseweb="input"],
.st-key-aai-filters [data-baseweb="select"] > div,
.st-key-aai-filters [data-baseweb="base-input"] {
    background-color: #FFFFFF !important;
    border: 1px solid #D9E3DF !important;
    border-radius: 10px !important;
    box-shadow: none !important;
}

/* Dropdown selected text */
.st-key-aai-filters [data-baseweb="select"] span,
.st-key-aai-filters [data-baseweb="select"] div {
    color: #064E43 !important;
}

/* Dropdown arrow */
.st-key-aai-filters [data-baseweb="select"] svg {
    fill: #064E43 !important;
    color: #064E43 !important;
}

/* Placeholder text */
.st-key-aai-filters input::placeholder {
    color: #8A9A94 !important;
    -webkit-text-fill-color: #8A9A94 !important;
}

/* Focused fields */
.st-key-aai-filters [data-baseweb="input"]:focus-within,
.st-key-aai-filters [data-baseweb="select"]:focus-within {
    border-color: #064E43 !important;
    box-shadow: 0 0 0 2px rgba(6, 78, 67, 0.10) !important;
}

/* Labels */
.st-key-aai-filters label,
.st-key-aai-filters label p {
    color: #315B51 !important;
}

/* Dropdown menu options */
[data-baseweb="popover"] li {
    color: #064E43 !important;
    background-color: #FFFFFF !important;
}

[data-baseweb="popover"] li:hover {
    background-color: #EAF3EF !important;
    color: #064E43 !important;
}

/* Selected dropdown option */
[data-baseweb="popover"] li[aria-selected="true"] {
    background-color: #EAF3EF !important;
    color: #064E43 !important;
}


/* =========================================
   BROWSE CARS SEARCH BAR
   NEBULA DRIVE THEME
========================================= */

/* Actual search widget key is browse_search */
.st-key-aai-toolbar .st-key-browse_search input {
    background: #FFFFFF !important;
    color: #064E43 !important;
    -webkit-text-fill-color: #064E43 !important;
    caret-color: #064E43 !important;
    border: none !important;
    font-size: 14px !important;
}

/* Search field outer container */
.st-key-aai-toolbar .st-key-browse_search [data-baseweb="input"] {
    background: #FFFFFF !important;
    border: 1px solid #D9E3DF !important;
    border-radius: 12px !important;
    min-height: 44px !important;
    box-shadow: none !important;
}

/* Placeholder */
.st-key-aai-toolbar .st-key-browse_search input::placeholder {
    color: #81958D !important;
    -webkit-text-fill-color: #81958D !important;
    opacity: 1 !important;
}

/* Focus */
.st-key-aai-toolbar .st-key-browse_search [data-baseweb="input"]:focus-within {
    border-color: #064E43 !important;
    box-shadow: 0 0 0 2px rgba(6, 78, 67, 0.10) !important;
}

/* Search label */
.st-key-aai-toolbar .st-key-browse_search label {
    color: #315B51 !important;
}

/* YEAR / KILOMETRES / OWNER DROPDOWNS */
.st-key-aai-filters [data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    border: 1px solid #D9E3DF !important;
    border-radius: 9px !important;
    min-height: 40px !important;
    box-shadow: none !important;
}

.st-key-aai-filters [data-baseweb="select"] input {
    color: #064E43 !important;
}

.st-key-aai-filters [data-baseweb="select"] div,
.st-key-aai-filters [data-baseweb="select"] span {
    color: #064E43 !important;
}

.st-key-aai-filters [data-baseweb="select"] svg {
    color: #064E43 !important;
    fill: #064E43 !important;
}



</style>
"""


st.markdown(PAGE_CSS, unsafe_allow_html=True)


# =========================================================
# SMALL HELPERS
# =========================================================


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
    text = str(value).strip()
    return "" if text.lower() in ("nan", "none", "null", "unknown") else text


def title_if_plain(text):
    return text.title() if text and (text.islower() or text.isupper()) else text


def values_for(df, cols, key):
    column = cols.get(key)
    if not column or column not in df.columns:
        return []
    values = df[column].dropna().astype(str).str.strip()
    values = values[
        values.ne("") & ~values.str.lower().isin(["nan", "none", "null", "unknown"])
    ]
    return sorted(values.unique().tolist(), key=str.casefold)


def car_name(row, cols, index):
    for key in ("name", "brand"):
        column = cols.get(key)
        if column and column in row.index:
            text = clean_text(row[column])
            if text:
                return title_if_plain(text)
    return f"Vehicle {index}"


def format_price(value):
    """₹9.80 Lakh / ₹1.25 Crore / ₹85,000."""
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "Price unavailable"
    if pd.isna(amount):
        return "Price unavailable"
    if amount >= 10_000_000:
        return f"₹{amount / 10_000_000:.2f} Crore"
    if amount >= LAKH:
        return f"₹{amount / LAKH:.2f} Lakh"
    return f"₹{amount:,.0f}"


def format_km(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    return "" if pd.isna(number) else f"{int(number):,} km"


def owner_key(value):
    text = clean_text(value).lower()
    try:
        number = float(text)
        if number == int(number):
            return str(int(number))
    except ValueError:
        pass
    return text


def owner_label(value):
    key = owner_key(value)
    if key.isdigit():
        return OWNER_WORDS.get(int(key), f"Owner {key}")
    return title_if_plain(clean_text(value))


def owner_sort_key(value):
    key = owner_key(value)
    return (0, int(key)) if key.isdigit() else (1, key)


def is_first_owner(value):
    key = owner_key(value)
    return key in ("1", "first", "1st", "first owner", "1st owner") or key.startswith("first")


def km_steps(max_km):
    base = [10_000, 20_000, 30_000, 40_000, 50_000, 75_000,
            100_000, 150_000, 200_000, 300_000]
    steps = [s for s in base if s <= max_km]
    if not steps or steps[-1] < max_km:
        steps.append(int(-(-max_km // 10_000) * 10_000))
    return steps


def find_certified_column(columns):
    for column in columns:
        if "certif" in str(column).lower():
            return column
    return None


def is_certified(value):
    return clean_text(value).lower() in ("1", "1.0", "true", "yes", "y", "certified")


def add_unsplash_tracking(url):
    if not url:
        return ""
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}utm_source=ai_autoinsight&utm_medium=referral"


def go_to(candidates, warning):
    for candidate in candidates:
        if (PROJECT_ROOT / candidate).is_file():
            st.switch_page(candidate)
            return
    st.warning(warning)


# =========================================================
# DATASET
# =========================================================

raw, dataset_path, error = load_dataset("used")

if raw is None:
    empty_state("Car catalogue unavailable", error)
    st.stop()

cols = resolve_columns(raw, "used")

if not cols.get("price"):
    empty_state(
        "Price column not found",
        f"Dataset: {dataset_path.name}. Available columns: "
        + ", ".join(map(str, raw.columns[:30])),
    )
    st.stop()

if not cols.get("name") and not cols.get("brand"):
    empty_state(
        "Car name not found",
        "The used-car dataset needs a car name or brand column.",
    )
    st.stop()

df = raw.copy()

# Original DataFrame indices are preserved: the prediction and comparison
# pages look the record up by this index.
for key in ("price", "km", "year"):
    column = cols.get(key)
    if column and column in df.columns:
        df[column] = numeric(df, column)

price_col = cols["price"]
df = df[df[price_col].notna() & (df[price_col] > 0)].copy()

if df.empty:
    empty_state("No priced cars found", "Check the price values in the source dataset.")
    st.stop()

certified_col = find_certified_column(df.columns)

# =========================================================
# IMAGES: local model image -> Unsplash -> default -> placeholder
# =========================================================


def normalize_key(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")


@st.cache_data(ttl=3600, show_spinner=False)
def find_online_car_image(model_name, access_key):
    if not model_name or not access_key:
        return None

    for query in (f"{model_name} car", f"{model_name} automobile"):
        try:
            response = requests.get(
                "https://api.unsplash.com/search/photos",
                params={"query": query, "per_page": 10, "orientation": "landscape"},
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
            words -= {"car", "cars", "automobile", "vehicle", "used", "new"}

            def match_score(photo):
                tags = photo.get("tags") or []
                meta = " ".join([
                    str(photo.get("alt_description") or ""),
                    str(photo.get("description") or ""),
                    " ".join(str(t.get("title") or "") for t in tags),
                ]).lower()
                return sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", meta))

            best = max(results, key=match_score)
            image_url = best.get("urls", {}).get("regular") or best.get("urls", {}).get("small")
            if not image_url or not image_url.startswith("https://"):
                continue

            user = best.get("user") or {}
            links = best.get("links") or {}
            return {
                "source": image_url,
                "photo_id": str(best.get("id", "")),
                "photographer": user.get("name") or "Unsplash photographer",
                "photographer_url": add_unsplash_tracking((user.get("links") or {}).get("html", "")),
                "unsplash_url": add_unsplash_tracking(links.get("html", "") or "https://unsplash.com"),
                "download_location": links.get("download_location", ""),
            }
        except (requests.RequestException, ValueError, TypeError):
            continue
    return None


def find_local_car_image(model_name):
    if not CAR_IMAGES_DIR.exists():
        return None
    target = normalize_key(model_name)
    for extension in IMAGE_EXTENSIONS:
        path = CAR_IMAGES_DIR / f"{target}{extension}"
        if path.is_file():
            return path
    files = {}
    for path in CAR_IMAGES_DIR.iterdir():
        if (
            path.is_file()
            and path.suffix.lower() in IMAGE_EXTENSIONS
            and path.name.lower() != "default_car.png"
        ):
            files[normalize_key(path.stem)] = path
    return files.get(target)


def track_unsplash_use(photo):
    if not photo or not UNSPLASH_ACCESS_KEY:
        return
    photo_id = photo.get("photo_id")
    download_location = photo.get("download_location")
    if not photo_id or not download_location:
        return
    tracked = st.session_state.setdefault("unsplash_tracked_ids", set())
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


def car_image(model_name):
    """Return (image_src, credit_html)."""
    local = find_local_car_image(model_name)
    if local:
        try:
            return image_to_data_uri(str(local), local.stat().st_mtime), ""
        except Exception:
            pass

    online = find_online_car_image(model_name, UNSPLASH_ACCESS_KEY)
    if online:
        track_unsplash_use(online)
        photographer = esc(online.get("photographer", "Unsplash photographer"))
        photographer_url = esc(online.get("photographer_url", ""))
        unsplash_url = esc(online.get("unsplash_url", ""))
        who = (
            f'<a href="{photographer_url}" target="_blank" rel="noopener noreferrer">{photographer}</a>'
            if photographer_url else photographer
        )
        credit = (
            f'Illustrative photo · {who} · '
            f'<a href="{unsplash_url}" target="_blank" rel="noopener noreferrer">Unsplash</a>'
        )
        return online["source"], credit

    if DEFAULT_CAR_IMAGE.is_file():
        try:
            return image_to_data_uri(str(DEFAULT_CAR_IMAGE), DEFAULT_CAR_IMAGE.stat().st_mtime), ""
        except Exception:
            pass
    return "", ""


def card_html(title, specs, price, image_src, badges, credit_html):
    image = (
        f'<img src="{esc(image_src)}" alt="{esc(title)}" loading="lazy">'
        if image_src else '<div class="aai-noimg">🚘</div>'
    )
    badge_html = "".join(
        f'<span class="aai-badge{" cert" if b == "Certified" else ""}">{esc(b)}</span>'
        for b in badges
    )
    return (
        '<div class="aai-img">'
        f"{image}"
        f'<div class="aai-badges">{badge_html}</div>'
        "</div>"
        f'<div class="aai-name">{esc(title)}</div>'
        f'<div class="aai-specs">{esc(specs)}</div>'
        f'<div class="aai-price">{esc(price)}</div>'
        + (f'<div class="aai-credit">{credit_html}</div>' if credit_html else "")
    )


# =========================================================
# FILTER OPTIONS (all from the real dataset)
# =========================================================

ss = st.session_state

# Search handed over from the homepage search bar.
homepage_query = ss.pop("homepage_car_query", "")
if homepage_query:
    ss["browse_search"] = homepage_query
    ss["browse_page"] = 1

ss.setdefault("browse_shortlist", [])
ss.setdefault("cmp_pick", [])
ss.setdefault("browse_page", 1)
ss.setdefault("browse_show_saved", False)
ss.setdefault("browse_search", "")

valid_indices = set(df.index)
ss["browse_shortlist"] = [i for i in ss["browse_shortlist"] if i in valid_indices]
ss["cmp_pick"] = [i for i in ss["cmp_pick"] if i in valid_indices][:MAX_COMPARE]

brand_values = values_for(df, cols, "brand")


def matches_featured(value, label):
    v, l = value.lower(), label.lower()
    return v == l or l.startswith(v) or v.startswith(l)


featured_brands = []
for label in FEATURED_BRANDS:
    for value in brand_values:
        if matches_featured(value, label) and value not in featured_brands:
            featured_brands.append(value)
other_brands = [b for b in brand_values if b not in featured_brands]

body_options = values_for(df, cols, "body")
fuel_options = values_for(df, cols, "fuel")
trans_options = values_for(df, cols, "transmission")
owner_options = sorted(values_for(df, cols, "owners"), key=owner_sort_key)

price_min_lakh = int(df[price_col].min() // LAKH)
price_max_lakh = int(-(-df[price_col].max() // LAKH))
if price_min_lakh >= price_max_lakh:
    price_max_lakh = price_min_lakh + 1

year_options = []
if cols.get("year") and cols["year"] in df.columns:
    year_options = sorted({int(y) for y in df[cols["year"]].dropna()}, reverse=True)

km_options = []
if cols.get("km") and cols["km"] in df.columns and df[cols["km"]].notna().any():
    km_options = km_steps(df[cols["km"]].max())

DEFAULTS = {
    "brands": [],
    "price": (price_min_lakh, price_max_lakh),
    "body": [],
    "fuel": [],
    "trans": [],
    "year_from": ANY,
    "year_to": ANY,
    "km_min": ANY,
    "km_max": ANY,
    "owner": ANY,
}

if "browse_filters" not in ss:
    ss["browse_filters"] = dict(DEFAULTS)

# Widget defaults (set through session state, not value=, to avoid warnings).
for i in range(len(featured_brands)):
    ss.setdefault(f"bf_brand_{i}", False)
ss.setdefault("bf_brand_more", [])
ss.setdefault("bf_price", DEFAULTS["price"])
for widget in ("bf_body", "bf_fuel", "bf_trans"):
    ss.setdefault(widget, [])
for widget in ("bf_year_from", "bf_year_to", "bf_km_min", "bf_km_max", "bf_owner"):
    ss.setdefault(widget, ANY)

# =========================================================
# FILTERING, CHIPS, SORTING
# =========================================================


def isin_text(series, selected):
    wanted = {s.lower() for s in selected}
    return series.astype(str).str.strip().str.lower().isin(wanted)


def apply_filters(frame, cols, f, search, only_ids=None):
    out = frame

    if only_ids is not None:
        out = out.loc[out.index.isin(only_ids)]

    query = search.strip().lower()
    if query:
        text_cols = [
            cols[k] for k in ("name", "brand")
            if cols.get(k) and cols[k] in out.columns
        ]
        if text_cols and not out.empty:
            haystack = out[text_cols].fillna("").astype(str).apply(" ".join, axis=1).str.lower()
            mask = pd.Series(True, index=out.index)
            for token in query.split():
                mask &= haystack.str.contains(re.escape(token), na=False)
            out = out[mask]

    if f["brands"] and cols.get("brand") in out.columns:
        out = out[isin_text(out[cols["brand"]], f["brands"])]

    low, high = f["price"]
    out = out[(out[price_col] >= low * LAKH) & (out[price_col] <= high * LAKH)]

    for key, option_key in (("body", "body"), ("fuel", "fuel"), ("transmission", "trans")):
        column = cols.get(key)
        if f[option_key] and column in out.columns:
            out = out[isin_text(out[column], f[option_key])]

    year_col = cols.get("year")
    if year_col in out.columns:
        if f["year_from"] != ANY:
            out = out[out[year_col] >= f["year_from"]]
        if f["year_to"] != ANY:
            out = out[out[year_col] <= f["year_to"]]

    km_col = cols.get("km")
    if km_col in out.columns:
        if f["km_min"] != ANY:
            out = out[out[km_col] >= f["km_min"]]
        if f["km_max"] != ANY:
            out = out[out[km_col] <= f["km_max"]]

    owners_col = cols.get("owners")
    if f["owner"] != ANY and owners_col in out.columns:
        out = out[out[owners_col].map(owner_key) == owner_key(f["owner"])]

    return out


def sort_frame(frame, cols, choice):
    year_col, km_col = cols.get("year"), cols.get("km")
    if choice == "Price: Low to High":
        return frame.sort_values(price_col, ascending=True)
    if choice == "Price: High to Low":
        return frame.sort_values(price_col, ascending=False)
    if choice == "Newest First" and year_col in frame.columns:
        return frame.sort_values(year_col, ascending=False, na_position="last")
    if choice == "Lowest Kilometres" and km_col in frame.columns:
        return frame.sort_values(km_col, ascending=True, na_position="last")
    # Recommended: newest, then lowest kilometres
    keys = [c for c in (year_col, km_col) if c and c in frame.columns]
    if keys:
        order = [False if c == year_col else True for c in keys]
        return frame.sort_values(keys, ascending=order, na_position="last")
    return frame


def active_chips(f, saved_only):
    chips = [(b, "brands", b) for b in f["brands"]]
    if tuple(f["price"]) != tuple(DEFAULTS["price"]):
        chips.append((f"₹{f['price'][0]}L – ₹{f['price'][1]}L", "price", None))
    for kind in ("body", "fuel", "trans"):
        chips += [(v, kind, v) for v in f[kind]]
    if f["year_from"] != ANY or f["year_to"] != ANY:
        a = "Any" if f["year_from"] == ANY else f["year_from"]
        b = "Any" if f["year_to"] == ANY else f["year_to"]
        chips.append((f"Year {a} – {b}", "year", None))
    if f["km_min"] != ANY or f["km_max"] != ANY:
        a = "0" if f["km_min"] == ANY else f"{int(f['km_min']):,}"
        b = "Any" if f["km_max"] == ANY else f"{int(f['km_max']):,}"
        chips.append((f"{a} – {b} km", "km", None))
    if f["owner"] != ANY:
        chips.append((owner_label(f["owner"]), "owner", None))
    if saved_only:
        chips.append(("Wishlist only", "saved", None))
    return chips


# =========================================================
# CALLBACKS (run before the rerun, so counts/hearts are correct)
# =========================================================


def reset_widgets():
    for i in range(len(featured_brands)):
        ss[f"bf_brand_{i}"] = False
    ss["bf_brand_more"] = []
    ss["bf_price"] = DEFAULTS["price"]
    ss["bf_body"] = []
    ss["bf_fuel"] = []
    ss["bf_trans"] = []
    ss["bf_year_from"] = ANY
    ss["bf_year_to"] = ANY
    ss["bf_km_min"] = ANY
    ss["bf_km_max"] = ANY
    ss["bf_owner"] = ANY


def apply_filters_cb():
    brands = [
        value for i, value in enumerate(featured_brands) if ss.get(f"bf_brand_{i}")
    ] + list(ss.get("bf_brand_more") or [])

    year_from, year_to = ss.get("bf_year_from", ANY), ss.get("bf_year_to", ANY)
    if ANY not in (year_from, year_to) and year_from > year_to:
        year_from, year_to = year_to, year_from

    km_min, km_max = ss.get("bf_km_min", ANY), ss.get("bf_km_max", ANY)
    if ANY not in (km_min, km_max) and km_min > km_max:
        km_min, km_max = km_max, km_min

    ss["browse_filters"] = {
        "brands": brands,
        "price": tuple(ss.get("bf_price", DEFAULTS["price"])),
        "body": list(ss.get("bf_body") or []),
        "fuel": list(ss.get("bf_fuel") or []),
        "trans": list(ss.get("bf_trans") or []),
        "year_from": year_from,
        "year_to": year_to,
        "km_min": km_min,
        "km_max": km_max,
        "owner": ss.get("bf_owner", ANY),
    }


def clear_all_cb():
    ss["browse_filters"] = dict(DEFAULTS)
    ss["browse_search"] = ""
    ss["browse_show_saved"] = False
    reset_widgets()


LIST_WIDGETS = {"body": "bf_body", "fuel": "bf_fuel", "trans": "bf_trans"}


def remove_chip_cb(kind, value):
    f = dict(ss["browse_filters"])

    if kind == "search":
        ss["browse_search"] = ""
    elif kind == "saved":
        ss["browse_show_saved"] = False
    elif kind == "brands":
        f["brands"] = [b for b in f["brands"] if b != value]
        if value in featured_brands:
            ss[f"bf_brand_{featured_brands.index(value)}"] = False
        else:
            ss["bf_brand_more"] = [b for b in (ss.get("bf_brand_more") or []) if b != value]
    elif kind in LIST_WIDGETS:
        f[kind] = [v for v in f[kind] if v != value]
        ss[LIST_WIDGETS[kind]] = list(f[kind])
    elif kind == "price":
        f["price"] = DEFAULTS["price"]
        ss["bf_price"] = DEFAULTS["price"]
    elif kind == "year":
        f["year_from"] = f["year_to"] = ANY
        ss["bf_year_from"] = ss["bf_year_to"] = ANY
    elif kind == "km":
        f["km_min"] = f["km_max"] = ANY
        ss["bf_km_min"] = ss["bf_km_max"] = ANY
    elif kind == "owner":
        f["owner"] = ANY
        ss["bf_owner"] = ANY

    ss["browse_filters"] = f


def toggle_saved_cb(index):
    shortlist = ss["browse_shortlist"]
    if index in shortlist:
        shortlist.remove(index)
    else:
        shortlist.append(index)


def toggle_compare_cb(index):
    picks = ss["cmp_pick"]
    if index in picks:
        picks.remove(index)
    elif len(picks) < MAX_COMPARE:
        picks.append(int(index))


def clear_compare_cb():
    ss["cmp_pick"] = []


def toggle_show_saved_cb():
    ss["browse_show_saved"] = not ss["browse_show_saved"]


def page_cb(delta):
    ss["browse_page"] = max(1, ss["browse_page"] + delta)


# =========================================================
# TOOLBAR: SEARCH + WISHLIST
# =========================================================

with st.container(key="aai-toolbar"):
    search_col, wish_col = st.columns([5, 1.3], vertical_alignment="center")

    with search_col:
        search = st.text_input(
            "Search cars",
            placeholder="Search by brand, model or variant...",
            label_visibility="collapsed",
            key="browse_search",
        )

    with wish_col:
        with st.container(key="aai-wishlist-on" if ss["browse_show_saved"] else "aai-wishlist"):
            st.button(
                f"♥ Wishlist ({len(ss['browse_shortlist'])})",
                key="aai_wishlist_btn",
                use_container_width=True,
                on_click=toggle_show_saved_cb,
                help="Show only the cars you have saved",
            )

# =========================================================
# LAYOUT: FILTERS | LISTING
# =========================================================

filter_col, listing_col = st.columns([1.05, 3.25], gap="large")


def pick_many(options, key):
    if not options:
        return []
    if hasattr(st, "pills"):
        return st.pills(
            "options", options, selection_mode="multi",
            key=key, label_visibility="collapsed",
        ) or []
    return st.multiselect("options", options, key=key, label_visibility="collapsed")


def field_label(text):
    st.markdown(f'<div class="aai-flabel">{esc(text)}</div>', unsafe_allow_html=True)


with filter_col:
    with st.container(key="aai-filters"):
        
        head_a, head_b = st.columns(
            [2.2, 1.2],
            vertical_alignment="center"
        )

        with head_a:
            st.markdown(
                '<div class="aai-panel-title">⛉ Refine Your Search</div>',
                unsafe_allow_html=True
            )

        with head_b:
            with st.container(key="aai-clear-all"):
                st.button(
                    "Clear All",
                    key="aai_clear_all",
                    on_click=clear_all_cb,
                    use_container_width=True
                )

        with st.form("aai_filter_form", border=False):
            if brand_values:
                field_label("Brand")
                for i, value in enumerate(featured_brands):
                    st.checkbox(value, key=f"bf_brand_{i}")
                if other_brands:
                    with st.expander("More brands"):
                        st.multiselect(
                            "More brands", other_brands, key="bf_brand_more",
                            label_visibility="collapsed", placeholder="Choose brands",
                        )
                st.divider()

            field_label("Budget")
            st.slider(
                "Budget (lakh)",
                min_value=price_min_lakh, max_value=price_max_lakh,
                step=1, format="₹%dL", key="bf_price",
                label_visibility="collapsed",
            )

            if body_options:
                field_label("Body Type")
                pick_many(body_options, "bf_body")

            if fuel_options:
                field_label("Fuel Type")
                pick_many(fuel_options, "bf_fuel")

            if trans_options:
                field_label("Transmission")
                pick_many(trans_options, "bf_trans")

            if year_options:
                field_label("Year")
                y1, y2 = st.columns(2)
                with y1:
                    st.selectbox(
                        "From Year", [ANY] + year_options[::-1], key="bf_year_from",
                        format_func=lambda v: "From Year" if v == ANY else str(v),
                        label_visibility="collapsed",
                    )
                with y2:
                    st.selectbox(
                        "To Year", [ANY] + year_options, key="bf_year_to",
                        format_func=lambda v: "To Year" if v == ANY else str(v),
                        label_visibility="collapsed",
                    )

            if km_options:
                field_label("Kilometres")
                k1, k2 = st.columns(2)
                with k1:
                    st.selectbox(
                        "Min Kms", [ANY] + km_options, key="bf_km_min",
                        format_func=lambda v: "Min Kms" if v == ANY else f"{int(v):,} km",
                        label_visibility="collapsed",
                    )
                with k2:
                    st.selectbox(
                        "Max Kms", [ANY] + km_options, key="bf_km_max",
                        format_func=lambda v: "Max Kms" if v == ANY else f"{int(v):,} km",
                        label_visibility="collapsed",
                    )

            if owner_options:
                field_label("Owner")
                st.selectbox(
                    "Owner", [ANY] + owner_options, key="bf_owner",
                    format_func=lambda v: "Any Owner" if v == ANY else owner_label(v),
                    label_visibility="collapsed",
                )

            st.write("")
            st.form_submit_button(
                "🔍 Apply Filters", type="primary",
                use_container_width=True, on_click=apply_filters_cb,
            )

# =========================================================
# FILTER, SORT, PAGINATE
# =========================================================

filters = ss["browse_filters"]
show_saved = ss["browse_show_saved"]

filtered = apply_filters(
    df, cols, filters, search,
    only_ids=ss["browse_shortlist"] if show_saved else None,
)

with listing_col:
    title_col, _gap, sortlabel_col, sort_col = st.columns(
        [3, 1.2, 0.8, 1.6], vertical_alignment="center"
    )

    with sort_col:
        sort_choice = st.selectbox(
            "Sort by", SORT_OPTIONS, key="aai_sort", label_visibility="collapsed"
        )
    with sortlabel_col:
        st.markdown('<div class="aai-sortlabel">Sort by:</div>', unsafe_allow_html=True)
    with title_col:
        st.markdown(
            '<div class="aai-title">Find Your Perfect Used Car</div>'
            f'<div class="aai-count">🛡 <b>{len(filtered):,}</b> '
            f'used car{"s" if len(filtered) != 1 else ""} found</div>',
            unsafe_allow_html=True,
        )

    chips = active_chips(filters, show_saved)
    if search.strip():
        chips.insert(0, (f"“{search.strip()}”", "search", None))

    if chips:
        with st.container(key="aai-chips"):
            shown_chips = chips[:8]
            chip_columns = st.columns([1] * len(shown_chips) + [max(1, 9 - len(shown_chips))])
            for position, (column, (label, kind, value)) in enumerate(zip(chip_columns, shown_chips)):
                with column:
                    st.button(
                        f"{label}  ✕", key=f"aai_chip_{position}",
                        on_click=remove_chip_cb, args=(kind, value),
                    )

    filtered = sort_frame(filtered, cols, sort_choice)

    # Back to page 1 whenever the result set changes.
    signature = repr((filters, search, sort_choice, show_saved))
    if ss.get("browse_signature") != signature:
        ss["browse_signature"] = signature
        ss["browse_page"] = 1

    total_pages = max(1, (len(filtered) + PAGE_SIZE - 1) // PAGE_SIZE)
    current_page = min(max(1, ss["browse_page"]), total_pages)
    ss["browse_page"] = current_page

    start = (current_page - 1) * PAGE_SIZE
    page_df = filtered.iloc[start:start + PAGE_SIZE]

    if filtered.empty:
        st.write("")
        if show_saved and not ss["browse_shortlist"]:
            st.info("You haven't saved any cars yet. Tap the heart on a car to save it.")
        else:
            st.info("No cars match your current selection. "
                    "Try widening your budget or removing some filters.")

    year_col = cols.get("year")
    fuel_col = cols.get("fuel")
    trans_col = cols.get("transmission")
    km_col = cols.get("km")
    owners_col = cols.get("owners")

    rows = list(page_df.iterrows())

    for row_start in range(0, len(rows), 3):
        with st.container(key=f"aai-row-{row_start}"):
            grid = st.columns(3, gap="medium")

            for column, (index, row) in zip(grid, rows[row_start:row_start + 3]):
                title = car_name(row, cols, index)
                image_src, credit = car_image(title)

                year_text = ""
                if year_col and year_col in row.index and pd.notna(row[year_col]):
                    year_text = str(int(row[year_col]))

                parts = [
                    year_text,
                    title_if_plain(clean_text(row[fuel_col])) if fuel_col and fuel_col in row.index else "",
                    title_if_plain(clean_text(row[trans_col])) if trans_col and trans_col in row.index else "",
                    format_km(row[km_col]) if km_col and km_col in row.index else "",
                ]
                specs = " • ".join(p for p in parts if p)

                badges = []
                if owners_col and owners_col in row.index and is_first_owner(row[owners_col]):
                    badges.append("First Owner")
                if certified_col and is_certified(row[certified_col]):
                    badges.append("Certified")

                saved = index in ss["browse_shortlist"]

                with column:
                    with st.container(key=f"aai-card-{index}"):
                        st.markdown(
                            card_html(title, specs, format_price(row[price_col]),
                                      image_src, badges, credit),
                            unsafe_allow_html=True,
                        )

                        with st.container(key=f"aai-heart-{'on-' if saved else ''}{index}"):
                            st.button(
                                "♥" if saved else "♡",
                                key=f"heart_{index}",
                                on_click=toggle_saved_cb,
                                args=(index,),
                                help="Remove from wishlist" if saved else "Save to wishlist",
                            )

                                                # View Price AI
                        if st.button(
                            "View Price AI",
                            key=f"predict_{index}",
                            type="primary",
                            use_container_width=True
                        ):
                            ss["selected_car_record"] = int(index)
                            go_to(
                                ["pages/price_prediction.py", "pages/predict_price.py"],
                                "The Price Predictor page was not found.",
                            )

                        # Compare button
                        picks = ss["cmp_pick"]

                        if index in picks:
                            st.button(
                                "✓ Added",
                                key=f"compare_{index}",
                                on_click=toggle_compare_cb,
                                args=(index,),
                                use_container_width=True
                            )
                        elif len(picks) >= MAX_COMPARE:
                            st.button(
                                f"Limit {MAX_COMPARE}",
                                key=f"compare_{index}",
                                disabled=True,
                                use_container_width=True
                            )
                        else:
                            st.button(
                                "＋ Compare",
                                key=f"compare_{index}",
                                on_click=toggle_compare_cb,
                                args=(index,),
                                use_container_width=True
                            )

        st.write("")

    # -----------------------------------------------------
    # PAGINATION
    # -----------------------------------------------------

    if total_pages > 1:
        with st.container(key="aai-pager"):
            prev_col, label_col, next_col = st.columns([1, 2, 1])
            with prev_col:
                st.button("← Previous", key="browse_previous",
                          disabled=current_page <= 1, on_click=page_cb,
                          args=(-1,), use_container_width=True)
            with label_col:
                st.markdown(
                    f'<div class="aai-page">Page <b>{current_page}</b> of <b>{total_pages}</b></div>',
                    unsafe_allow_html=True,
                )
            with next_col:
                st.button("Next →", key="browse_next",
                          disabled=current_page >= total_pages, on_click=page_cb,
                          args=(1,), use_container_width=True)

    st.caption("Prices and vehicles come from the project's dataset. "
               "They are not verified live dealer listings.")

# =========================================================
# FLOATING COMPARISON BAR (reads/writes ss["cmp_pick"])
# =========================================================

compare_picks = [i for i in ss["cmp_pick"] if i in df.index]

if compare_picks:
    count = len(compare_picks)
    with st.container(key="aai-tray"):
        go_col, clear_col = st.columns([4, 1.2])
        with go_col:
            if count >= 2:
                with st.container(key="aai-tray-go"):
                   if st.button(
                    f"⚖ {count} Cars Selected • Compare Now →",
                    key="aai_tray_go",
                    use_container_width=True,
                ):
                    st.session_state["cmp_pick"] = compare_picks
                    st.switch_page("pages/comparison.py")
            else:
                st.button("1 Car Selected • Add one more", key="aai_tray_wait",
                          disabled=True, use_container_width=True)
        with clear_col:
            st.button("Clear", key="aai_tray_clear",
                      on_click=clear_compare_cb, use_container_width=True)

# =========================================================
# SAVED CARS
# =========================================================

shortlist = [i for i in ss["browse_shortlist"] if i in df.index]

with st.expander(f"Your saved cars ({len(shortlist)})", expanded=False):
    if shortlist:
        saved_df = df.loc[shortlist].copy()
        display_cols = [
            c for c in (
                cols.get("name"), cols.get("brand"), cols.get("year"),
                cols.get("fuel"), cols.get("km"), cols.get("price"), cols.get("city"),
            )
            if c and c in saved_df.columns
        ]
        st.dataframe(saved_df[display_cols], use_container_width=True, hide_index=True)
        st.download_button(
            "Download shortlist CSV",
            data=saved_df.to_csv(index=False).encode("utf-8"),
            file_name="ai_autoinsight_shortlist.csv",
            mime="text/csv",
            key="download_shortlist",
        )
        st.button("Clear shortlist", key="clear_shortlist",
                  on_click=lambda: ss.update(browse_shortlist=[]))
    else:
        st.caption("Cars you save with the heart icon will appear here.")

footer()