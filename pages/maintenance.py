"""
AI-AutoInsight | Car Care & Resale page
File: pages/maintenance.py

Uses only helpers that already exist in the project:
  database.data_loader : find_col, load_dataset, locate, numeric, resolve_columns
  database.nebula      : RISK_COLORS, footer, inject_theme, require_login, show_fig, top_nav

Models and datasets are the existing ones (nothing new is trained or created):
  models/maintenance_risk_model.pkl (or the project root, as before)
  models/gradient_boosting_price_model.pkl + models/price_model_features.pkl
  data/cleaned/used_cars_feature_engineered.csv
"""

import base64
import html
import os
import re
import sys
from pathlib import Path
import requests
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import joblib
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from database.nebula import footer

from database.data_loader import find_col, load_dataset, locate, numeric, resolve_columns
from database.nebula import (
    RISK_COLORS,
    footer,
    inject_theme,
    require_login,
    show_fig,
    top_nav,
)

# ============================================================
# PAGE SETUP  (same order as the other pages: nav, theme, login)
# ============================================================
st.set_page_config(
    page_title="Car Care & Resale | AI-AutoInsight",
    page_icon="🔧",
    layout="wide",
    initial_sidebar_state="expanded",
)

top_nav(active="Car Care")
inject_theme()
require_login()

# ============================================================
# CONSTANTS
# ============================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env", override=True)
UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

MODEL_DIR = PROJECT_ROOT / "models"
DATA_DIR = PROJECT_ROOT / "data" / "cleaned"
IMAGES_DIR = PROJECT_ROOT / "images" / "cars"

PRICE_MODEL_PATH = MODEL_DIR / "gradient_boosting_price_model.pkl"
PRICE_FEATURES_PATH = MODEL_DIR / "price_model_features.pkl"
ENGINEERED_DATA_PATH = DATA_DIR / "used_cars_feature_engineered.csv"

MAINTENANCE_MODEL_CANDIDATES = [
    MODEL_DIR / "maintenance_risk_model.pkl",
    MODEL_DIR / "maintenance_model.pkl",
    PROJECT_ROOT / "maintenance_risk_model.pkl",
]

CURRENT_YEAR = pd.Timestamp.now().year

FOREST = "#064E43"
FOREST_DARK = "#073B37"
EMERALD = "#087A65"
GOLD = "#D9BC82"
SOFT_BG = "#F3F5F2"
INK = "#10231F"
MUTED = "#5F716A"
BORDER = "#E2E9E1"

# Typical error of the existing price model (MAE) from your Price Intelligence
# work. It is only used to draw an indicative range around the model estimate.
# Update it here if you retrain the price model.
PRICE_MODEL_TYPICAL_ERROR = 51438.83

DEAL_THRESHOLD_PCT = 3.0  # same threshold the Compare Cars page uses
MAX_COMPARE_CARS = 4  # Compare Cars limit

# Pages used by the buttons: the first file that exists is opened.
PAGE_TARGETS = {
    "browse": ["pages/discover_cars.py", "pages/browse_cars.py"],
    "price": ["pages/price_prediction.py", "pages/predict_price.py"],
    "compare": ["pages/comparison.py"],
    "advisor": ["pages/ai_advisor.py"],
}
PAGE_NAMES = {
    "browse": "Browse Used Cars",
    "price": "Price Intelligence",
    "compare": "Compare Cars",
    "advisor": "AI Car Advisor",
}

# Fields used to prove that a car in the browse dataset is the same car as a
# row in the maintenance dataset.
FIELD_CANDIDATES = {
    "name": ["car_name", "name", "vehicle_name"],
    "year": ["yr_mfr", "manufacturing_year", "model_year", "year"],
    "km": ["kms_run", "km_driven", "kilometers_driven", "kilometres", "mileage_km"],
    "price": ["sale_price", "selling_price", "price", "price_inr"],
    "fuel": ["fuel_type", "fuel"],
    "city": ["city"],
    "transmission": ["transmission", "transmission_type", "gearbox"],
    "variant": ["variant"],
    "owners": ["total_owners", "owner", "owner_type", "owners"],
}
CORE_FIELDS = ("name", "year", "km", "price")
EXTRA_FIELDS = ("fuel", "city", "transmission", "variant", "owners")
NUMERIC_KEY_FIELDS = {"year", "km", "price", "owners"}

# ============================================================
# STYLES
# ============================================================
PAGE_CSS = """
<style>
[data-testid="stHeadingWithActionElements"] { scroll-margin-top: 90px; }

/* ---------- Section headings ---------- */
[data-testid="stHeadingWithActionElements"] h2 {
    font-family: 'Manrope', 'DM Sans', sans-serif !important;
    font-weight: 800 !important;
    font-size: 1.7rem !important;
    letter-spacing: -.01em;
    padding-bottom: 6px !important;
    margin-top: 1.4rem !important;
    border-bottom: 3px solid #D9BC82;
    display: inline-block;
}

/* ---------- Hero ---------- */
.st-key-aai_hero {
    position: relative;
    overflow: hidden;
    border: 5px solid #064E43;
    border-radius: 26px;
    padding: 34px 30px 30px 40px !important;
    background:
        radial-gradient(circle at 78% 30%, rgba(217,188,130,.20), transparent 38%),
        radial-gradient(circle at 92% 88%, rgba(8,122,101,.16), transparent 42%),
        linear-gradient(100deg, #FFFFFF 0%, #FAFBF8 46%, #E6F0EA 100%);
    box-shadow: 0 14px 38px rgba(6,78,67,.14);
    margin-bottom: 8px;
}
.aai-hero-title {
    font-family: 'Manrope', 'DM Sans', sans-serif;
    font-weight: 800; color: #10231F;
    font-size: clamp(2.1rem, 4.2vw, 3.7rem);
    line-height: 1.05; letter-spacing: -.02em; margin: 0;
}
.aai-hero-sub {
    color: #26403A; font-size: clamp(1.02rem, 1.6vw, 1.4rem);
    font-weight: 600; margin: 14px 0 26px 0;
}
.aai-hero-list { list-style: none; margin: 0 0 26px 0; padding: 0; }
.aai-hero-list li {
    display: flex; align-items: center; gap: 16px;
    font-size: clamp(1rem, 1.5vw, 1.35rem); font-weight: 700;
    color: #10231F; margin: 0 0 15px 0;
}
.aai-tick {
    width: 38px; height: 38px; border-radius: 50%; flex-shrink: 0;
    background: linear-gradient(145deg, #087A65, #064E43);
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 4px 10px rgba(6,78,67,.28);
}
.aai-cta, .aai-cta:visited {
    display: inline-flex; align-items: center; gap: 12px;
    background: #064E43; color: #FFFFFF !important;
    font-weight: 800; font-size: 1.15rem;
    padding: 15px 30px; border-radius: 15px; text-decoration: none !important;
    border: 2px solid #064E43;
    box-shadow: 0 8px 20px rgba(6,78,67,.30);
    transition: transform .15s ease, box-shadow .15s ease;
}
.aai-cta:hover { transform: translateY(-2px); box-shadow: 0 12px 26px rgba(6,78,67,.36); }
.aai-hero-art { width: 100%; height: auto; display: block; }

/* ---------- Generic card ---------- */
.aai-card {
    background: #FFFFFF; border: 1px solid #E2E9E1; border-radius: 20px;
    padding: 22px 24px; box-shadow: 0 6px 20px rgba(6,78,67,.07);
    color: #10231F; height: 100%;
}
.aai-card h3 { margin: 0 0 6px 0; font-size: 1.15rem; color: #10231F; }
.aai-card p  { margin: 0; color: #43584F; }
.aai-kicker {
    font-size: 11px; font-weight: 800; letter-spacing: 1.6px;
    color: #087A65; text-transform: uppercase; margin-bottom: 6px;
}
.aai-muted { color: #5F716A; font-size: .9rem; }

/* ---------- Vehicle overview ---------- */
.aai-vehicle {
    display: grid; grid-template-columns: minmax(220px, 300px) 1fr minmax(230px, 300px);
    gap: 24px; align-items: stretch;
    background: #FFFFFF; border: 1px solid #E2E9E1; border-radius: 22px;
    padding: 22px; box-shadow: 0 8px 26px rgba(6,78,67,.08); color: #10231F;
}
@media (max-width: 1100px) { .aai-vehicle { grid-template-columns: 1fr; } }
.aai-vehicle-img {
    width: 100%;
    height: 220px;
    min-height: 220px;
    border-radius: 16px;
    overflow: hidden;
    background: #EEF3EC;
    display: flex;
    align-items: center;
    justify-content: center;
}

.aai-vehicle-img,
.aai-sim-img {
    position: relative;
    overflow: hidden;
}

.aai-vehicle-img {
    height: 220px;
    min-height: 220px;
    border-radius: 16px;
}

.aai-sim-img {
    height: 160px;
    min-height: 160px;
    border-radius: 12px;
}

.aai-vehicle-img img,
.aai-sim-img img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}
.aai-vehicle-title {
    font-family: 'Manrope','DM Sans',sans-serif; font-weight: 800;
    font-size: 1.75rem; line-height: 1.15; margin: 0 0 4px 0; color: #10231F;
}
.aai-chip-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 16px 0; }
.aai-chip {
    background: #EAF3EE; color: #064E43; border-radius: 999px;
    padding: 5px 13px; font-size: .82rem; font-weight: 700;
}
.aai-chip.gold { background: #F7EFDC; color: #7A5C1B; }
.aai-stats { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 12px; }
@media (max-width: 900px) { .aai-stats { grid-template-columns: repeat(2, minmax(0,1fr)); } }
.aai-stat { background: #F6F8F5; border-radius: 12px; padding: 10px 12px; }
.aai-stat-label { font-size: 11px; font-weight: 700; color: #6B7C75; letter-spacing: .6px; text-transform: uppercase; }
.aai-stat-value { font-size: 1.02rem; font-weight: 800; color: #10231F; margin-top: 2px; }
.aai-value-panel {
    border-radius: 16px; padding: 18px 20px; color: #FFFFFF;
    background: linear-gradient(150deg, #087A65 0%, #064E43 60%, #073B37 100%);
    display: flex; flex-direction: column; justify-content: center; gap: 4px;
}
.aai-value-panel .lbl { font-size: 11px; font-weight: 800; letter-spacing: 1.4px; color: #D9BC82; text-transform: uppercase; }
.aai-value-panel .big { font-size: 2rem; font-weight: 800; line-height: 1.1; }
.aai-value-panel .sml { font-size: .85rem; opacity: .86; }
.aai-value-panel hr { border: none; border-top: 1px solid rgba(255,255,255,.22); margin: 10px 0; }

/* ---------- Risk gauge ---------- */
.aai-risk-title { font-family: 'Manrope','DM Sans',sans-serif; font-size: 1.9rem; font-weight: 800; margin: 2px 0 6px 0; }
.aai-gauge { margin: 18px 0 8px 0; }
.aai-gauge-bar { position: relative; display: flex; gap: 6px; height: 14px; }
.aai-gauge-bar .seg { flex: 1; border-radius: 8px; opacity: .28; }
.aai-gauge-bar .seg.on { opacity: 1; }
.aai-gauge-bar .seg.low  { background: #2E8B57; }
.aai-gauge-bar .seg.mod  { background: #D9A441; }
.aai-gauge-bar .seg.high { background: #D9534F; }
.aai-gauge-labels { display: flex; justify-content: space-between; font-size: .78rem; font-weight: 700; color: #5F716A; margin-top: 6px; }
.aai-factor {
    display: flex; gap: 12px; align-items: flex-start;
    padding: 12px 0; border-bottom: 1px solid #EDF0EB;
}
.aai-factor:last-child { border-bottom: none; }
.aai-factor-icon {
    width: 30px; height: 30px; border-radius: 50%; flex-shrink: 0;
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: .95rem;
}
.aai-factor-icon.ok   { background: #E3F2EA; color: #2E8B57; }
.aai-factor-icon.warn { background: #FBEFD5; color: #B07C14; }
.aai-factor-icon.info { background: #EDF0EB; color: #5F716A; }
.aai-factor-title { font-weight: 800; color: #10231F; }
.aai-factor-text  { font-size: .88rem; color: #5F716A; }

/* ---------- Recommendations ---------- */
.aai-reco-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 14px; }
.aai-reco {
    background: #FFFFFF; border: 1px solid #E2E9E1; border-radius: 16px;
    padding: 16px 18px; box-shadow: 0 4px 14px rgba(6,78,67,.05); color: #10231F;
}
.aai-reco-head { display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }
.aai-reco-icon { font-size: 1.4rem; }
.aai-reco-title { font-weight: 800; flex: 1; }
.aai-badge { font-size: 10.5px; font-weight: 800; padding: 3px 9px; border-radius: 999px; letter-spacing: .4px; }
.aai-badge.priority { background: #F7EFDC; color: #7A5C1B; }
.aai-badge.routine  { background: #E3F2EA; color: #236B47; }
.aai-reco-text { font-size: .9rem; color: #43584F; }
.aai-note {
    background: #F7F9F6; border-left: 4px solid #D9BC82; border-radius: 10px;
    padding: 11px 15px; color: #43584F; font-size: .9rem; margin: 6px 0 14px 0;
}

/* ---------- Value cards ---------- */
.aai-metric-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; }
.aai-metric {
    background: #FFFFFF; border: 1px solid #E2E9E1; border-radius: 18px;
    padding: 18px 20px; box-shadow: 0 5px 16px rgba(6,78,67,.06); color: #10231F;
}
.aai-metric.accent { border-color: #064E43; background: linear-gradient(160deg,#F2F8F5,#FFFFFF); }
.aai-metric.gold { border-color: #D9BC82; background: linear-gradient(160deg,#FBF6EA,#FFFFFF); }
.aai-metric .lbl { font-size: 11px; font-weight: 800; letter-spacing: 1.2px; color: #6B7C75; text-transform: uppercase; }
.aai-metric .val { font-size: 1.6rem; font-weight: 800; margin-top: 6px; line-height: 1.15; }
.aai-metric .sub { font-size: .82rem; color: #5F716A; margin-top: 4px; }
.aai-verdict { border-radius: 14px; padding: 14px 18px; margin: 14px 0 4px 0; font-weight: 600; }
.aai-verdict.good  { background: #E3F2EA; color: #1F6040; }
.aai-verdict.watch { background: #FBEFD5; color: #7A5410; }
.aai-verdict.neutral { background: #EDF3EF; color: #2C4A41; }

.aai-compare-row { display: grid; grid-template-columns: 150px 1fr 190px; gap: 12px; align-items: center; padding: 9px 0; border-bottom: 1px solid #EDF0EB; }
.aai-compare-row:last-child { border-bottom: none; }
.aai-compare-label { font-weight: 800; color: #10231F; font-size: .92rem; }
.aai-track { position: relative; height: 10px; border-radius: 8px; background: #E8EEE9; }
.aai-track span { position: absolute; top: -4px; width: 18px; height: 18px; border-radius: 50%; background: #064E43; border: 3px solid #FFFFFF; box-shadow: 0 2px 6px rgba(0,0,0,.25); transform: translateX(-50%); }
.aai-compare-text { font-size: .84rem; color: #5F716A; text-align: right; }
@media (max-width: 800px) { .aai-compare-row { grid-template-columns: 1fr; } .aai-compare-text { text-align: left; } }

/* ---------- Similar cars ---------- */
.aai-sim-card {
    background: #FFFFFF; border: 1px solid #E2E9E1; border-radius: 18px; overflow: hidden;
    box-shadow: 0 5px 16px rgba(6,78,67,.07); color: #10231F;
}
.aai-sim-img {
    width: 100%;
    height: 160px;
    min-height: 160px;
    background: #EEF3EC;
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    position: relative;
}

.aai-sim-img img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
}
.aai-sim-body { padding: 14px 16px 12px 16px; }
.aai-sim-name { font-weight: 800; font-size: 1.02rem; line-height: 1.2; }
.aai-sim-price { font-weight: 800; color: #064E43; font-size: 1.2rem; margin: 6px 0 4px 0; }
.aai-sim-meta { font-size: .82rem; color: #5F716A; }

/* ---------- Checklist ---------- */
.aai-point-head { display: flex; align-items: center; gap: 10px; margin: 14px 0 2px 0; }
.aai-point-no {
    width: 28px; height: 28px; border-radius: 50%; background: #064E43; color: #FFFFFF;
    font-weight: 800; font-size: .85rem; display: flex; align-items: center; justify-content: center;
}
.aai-point-title { font-weight: 800; color: inherit; font-size: 1.02rem; }
.aai-listing-chip { font-size: 11px; font-weight: 700; padding: 3px 9px; border-radius: 999px; background: #EDF3EF; color: #2C4A41; }

/* ---------- Empty state ---------- */
.aai-empty {
    text-align: center; padding: 46px 24px; background: #FFFFFF;
    border: 1px dashed #B9CFC5; border-radius: 22px; color: #10231F;
}
.aai-empty h3 { font-family: 'Manrope','DM Sans',sans-serif; font-size: 1.5rem; margin: 12px 0 6px 0; }
.aai-empty p { color: #5F716A; max-width: 520px; margin: 0 auto; }


/* =========================================
   CAR CARE — FOREST GREEN BUTTON THEME
========================================= */

/* All Streamlit buttons inside Car Care page */
.st-key-aai_actions button,
.st-key-aai_empty_actions button,
.stDownloadButton button {
    background: #064E43 !important;
    background-color: #064E43 !important;
    color: #FFFFFF !important;
    border: 1.5px solid #064E43 !important;
    border-radius: 11px !important;
    font-weight: 700 !important;
    min-height: 44px !important;
    box-shadow: 0 3px 9px rgba(6, 78, 67, 0.12) !important;
    opacity: 1 !important;
}

/* Force all inner button text and icons to white */
.st-key-aai_actions button *,
.st-key-aai_empty_actions button *,
.stDownloadButton button * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    fill: #FFFFFF !important;
}

/* Hover effect */
.st-key-aai_actions button:hover,
.st-key-aai_empty_actions button:hover,
.stDownloadButton button:hover {
    background: #073B37 !important;
    background-color: #073B37 !important;
    border-color: #D9BC82 !important;
    color: #FFFFFF !important;
}

/* Focus effect */
.st-key-aai_actions button:focus,
.st-key-aai_empty_actions button:focus,
.stDownloadButton button:focus {
    color: #FFFFFF !important;
    border-color: #D9BC82 !important;
    box-shadow: 0 0 0 2px rgba(217, 188, 130, 0.35) !important;
}

/* Disabled buttons */
.st-key-aai_actions button:disabled,
.st-key-aai_empty_actions button:disabled,
.stDownloadButton button:disabled {
    background: #A7BDB7 !important;
    color: #FFFFFF !important;
    opacity: 0.75 !important;
}


/* =========================================
   MAINTENANCE PAGE — CONTENT BUTTONS ONLY
========================================= */

/* Main action buttons */
.st-key-aai_actions button,
.st-key-aai_empty_actions button {
    background: #064E43 !important;
    color: #FFFFFF !important;
    border: 1px solid #064E43 !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    min-height: 44px !important;
}

/* Button text */
.st-key-aai_actions button *,
.st-key-aai_empty_actions button * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}

/* Hover */
.st-key-aai_actions button:hover,
.st-key-aai_empty_actions button:hover {
    background: #073B37 !important;
    border-color: #D9BC82 !important;
}

/* Focus */
.st-key-aai_actions button:focus,
.st-key-aai_empty_actions button:focus {
    box-shadow: 0 0 0 2px rgba(217, 188, 130, 0.35) !important;
}

/* Disabled */
.st-key-aai_actions button:disabled,
.st-key-aai_empty_actions button:disabled {
    background: #A7BDB7 !important;
    color: #FFFFFF !important;
    opacity: 0.75 !important;
}
</style>
"""

st.markdown(PAGE_CSS, unsafe_allow_html=True)

# ============================================================
# GENERIC HELPERS
# ============================================================
E = html.escape


def flat(markup):
    """Collapse indented HTML to one line so Markdown never treats it as code."""
    return " ".join(line.strip() for line in str(markup).strip().splitlines() if line.strip())


def render(markup):
    st.markdown(flat(markup), unsafe_allow_html=True)


def clean_text(value, fallback=""):
    if value is None:
        return fallback
    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        pass
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "nat", "<na>"}:
        return fallback
    return text


_UPPER_WORDS = {"bmw": "BMW", "mg": "MG", "cng": "CNG", "lpg": "LPG", "vw": "VW",
                "suv": "SUV", "mpv": "MPV", "ev": "EV", "rto": "RTO"}


def pretty(value, fallback="Not available"):
    """'maruti swift' -> 'Maruti Swift', 'petrol & cng' -> 'Petrol & CNG'."""
    text = clean_text(value)
    if not text:
        return fallback
    words = []
    for word in text.split():
        words.append(_UPPER_WORDS.get(word.lower(), word if word.isupper() and len(word) > 1 else word.capitalize()))
    return " ".join(words)


def indian_number(value):
    """1234567 -> 12,34,567 (Indian digit grouping)."""
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return "Not available"
    digits = str(abs(number))
    if len(digits) > 3:
        head, tail = digits[:-3], digits[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        digits = ",".join(parts + [tail])
    return ("-" if number < 0 else "") + digits


def rupees(value):
    try:
        value = float(value)
        if pd.isna(value):
            return "Not available"
        if value >= 10000000:
            return f"₹{value / 10000000:.2f} Cr"
        if value >= 100000:
            return f"₹{value / 100000:.2f} L"
        return f"₹{value:,.0f}"
    except (TypeError, ValueError):
        return "Not available"


def format_kms(value):
    try:
        kms = float(value)
    except (TypeError, ValueError):
        return "Not available"
    if pd.isna(kms) or kms < 0:
        return "Not available"
    return f"{indian_number(kms)} km"


def ordinal_owner(value):
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return None
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix} owner"


def same_value(a, b, numeric_field=False):
    """Tolerant comparison used for identity checks (never a strict .equals)."""
    try:
        if pd.isna(a) or pd.isna(b):
            return False
    except (TypeError, ValueError):
        return False
    if numeric_field:
        try:
            return bool(np.isclose(float(a), float(b), rtol=1e-5, atol=0.01))
        except (TypeError, ValueError):
            return False
    return str(a).strip().casefold() == str(b).strip().casefold()


def go_to_page(key):
    for candidate in PAGE_TARGETS[key]:
        if (PROJECT_ROOT / candidate).is_file():
            st.switch_page(candidate)
            return
    st.warning(f"The {PAGE_NAMES[key]} page could not be found.")


# ============================================================
# VEHICLE MATCHING  (browse dataset  ->  maintenance dataset)
# ============================================================
def _key_part(series, field):
    """Normalised, comparable values for one identity field."""
    if field in NUMERIC_KEY_FIELDS:
        numbers = pd.to_numeric(series, errors="coerce").round(0)
        return [None if pd.isna(v) else int(v) for v in numbers.tolist()]
    out = []
    for value in series.tolist():
        text = clean_text(value).casefold()
        out.append(text or None)
    return out


def compute_vehicle_map(used, risk):
    """
    Map every record of the browse dataset (`used`) to its row position in the
    maintenance dataset (`risk`) using verified vehicle attributes.

    * A car is only linked when ALL core attributes (name, year, kilometres,
      price) agree, plus every extra attribute that is comparable in both files.
    * Row position is used only when the attributes at that position agree.
    * Otherwise the car is looked up by its attributes and linked only when
      exactly one record matches.
    * A car that cannot be linked reliably is left out (never guessed).

    Returns (mapping {browse index label: risk row position}, report dict).
    """
    report = {
        "total": len(used), "risk_rows": len(risk), "matched": 0,
        "by_position": 0, "by_lookup": 0, "unmatched": 0,
        "same_order": False, "fields": [], "ignored": [], "reason": "",
    }
    used_cols = {f: find_col(used, FIELD_CANDIDATES[f]) for f in FIELD_CANDIDATES}
    risk_cols = {f: find_col(risk, FIELD_CANDIDATES[f]) for f in FIELD_CANDIDATES}

    for field in CORE_FIELDS:
        if not used_cols[field] or not risk_cols[field]:
            report["reason"] = f"missing_{field}"
            return {}, report

    parts_u = {f: _key_part(used[used_cols[f]], f) for f in CORE_FIELDS}
    parts_r = {f: _key_part(risk[risk_cols[f]], f) for f in CORE_FIELDS}
    n_used, n_risk = len(used), len(risk)
    same_len = n_used == n_risk

    def link(keys_u, keys_r):
        """Return (positions list, by_position count) for the given key lists."""
        by_key = {}
        for pos, key in enumerate(keys_r):
            if key[0] is not None:
                by_key.setdefault(key, []).append(pos)
        positions, by_pos = [], 0
        for i, key in enumerate(keys_u):
            if key[0] is None:
                positions.append(-1)
            elif same_len and keys_r[i] == key:
                positions.append(i)
                by_pos += 1
            else:
                found = by_key.get(key)
                positions.append(found[0] if found and len(found) == 1 else -1)
        return positions, by_pos

    keys_u = list(zip(*[parts_u[f] for f in CORE_FIELDS]))
    keys_r = list(zip(*[parts_r[f] for f in CORE_FIELDS]))
    first_pass, _ = link(keys_u, keys_r)

    fields = list(CORE_FIELDS)
    for field in EXTRA_FIELDS:
        if not used_cols[field] or not risk_cols[field]:
            continue
        pu = _key_part(used[used_cols[field]], field)
        pr = _key_part(risk[risk_cols[field]], field)
        compared = agreed = 0
        for i, pos in enumerate(first_pass):
            if pos >= 0:
                compared += 1
                agreed += 1 if pu[i] == pr[pos] else 0
        if compared >= 50 and agreed / compared >= 0.995:
            fields.append(field)
            parts_u[field], parts_r[field] = pu, pr
        else:
            report["ignored"].append(field)  # stored differently in the two files

    keys_u = list(zip(*[parts_u[f] for f in fields]))
    keys_r = list(zip(*[parts_r[f] for f in fields]))
    positions, by_pos = link(keys_u, keys_r)

    mapping = {label: pos for label, pos in zip(used.index.tolist(), positions) if pos >= 0}
    report.update(
        matched=len(mapping), by_position=by_pos, by_lookup=len(mapping) - by_pos,
        unmatched=n_used - len(mapping), fields=fields,
        same_order=bool(same_len and by_pos == n_used),
    )
    return mapping, report


# ============================================================
# CACHED DATA LOADERS
# ============================================================
def _mtime(path):
    try:
        return Path(path).stat().st_mtime if path else 0.0
    except OSError:
        return 0.0


@st.cache_data(show_spinner=False)
def prepare_market(path_str, modified):
    """Browse dataset in a clean, typed form. Original index labels are kept."""
    df, _, _ = load_dataset("used")
    if df is None:
        return None
    cols = resolve_columns(df, "used")

    def text(col):
        if not col or col not in df.columns:
            return pd.Series("", index=df.index)
        return df[col].map(clean_text)

    def num(col):
        if not col or col not in df.columns:
            return pd.Series(np.nan, index=df.index)
        return numeric(df, col)

    out = pd.DataFrame(index=df.index)
    out["name"] = text(cols.get("name"))
    out["make"] = text(cols.get("brand"))
    out["model"] = text(find_col(df, ["model", "car_model", "model_name"]))
    out["body"] = text(cols.get("body"))
    out["fuel"] = text(cols.get("fuel"))
    out["trans"] = text(cols.get("transmission"))
    out["city"] = text(cols.get("city"))
    out["fitness"] = text(find_col(df, ["fitness_certificate"]))
    out["owners_text"] = text(cols.get("owners"))
    out["owners"] = num(cols.get("owners"))

    year = num(cols.get("year"))
    out["year"] = year.where((year >= 1950) & (year <= CURRENT_YEAR))
    km = num(cols.get("km"))
    out["km"] = km.where(km >= 0)
    price = num(cols.get("price"))
    out["price"] = price.where(price > 0)
    out["age"] = CURRENT_YEAR - out["year"]

    for key in ("fuel", "body", "make", "model"):
        out[f"{key}_key"] = out[key].str.strip().str.casefold()
    return out


@st.cache_data(show_spinner=False)
def get_vehicle_map(used_path, used_modified, risk_path, risk_modified):
    used, _, _ = load_dataset("used")
    risk, _, _ = load_dataset("risk")
    if used is None or risk is None:
        return {}, {"reason": "missing_data"}
    return compute_vehicle_map(used, risk)


@st.cache_data(show_spinner=False)
def car_options(path_str, modified):
    """Car picker data: (labels, {label: record index}, {record index: label})."""
    market = prepare_market(path_str, modified)
    if market is None:
        return [], {}, {}
    labels = []
    for name, year, fuel, city in zip(market["name"], market["year"], market["fuel"], market["city"]):
        year_text = str(int(year)) if pd.notna(year) else "Year n/a"
        labels.append(" · ".join([pretty(name, "Used car"), year_text, pretty(fuel, "Fuel n/a"), pretty(city, "City n/a")]))
    label_series = pd.Series(labels, index=market.index)
    duplicated = label_series.duplicated(keep=False)
    final = {}
    for index, label, dup in zip(market.index.tolist(), labels, duplicated.tolist()):
        final[f"{label} · #{index}" if dup else label] = index
    return list(final.keys()), final, {index: label for label, index in final.items()}


@st.cache_resource(show_spinner=False)
def load_maintenance_model():
    for candidate in MAINTENANCE_MODEL_CANDIDATES:
        if candidate.exists():
            try:
                model = joblib.load(candidate)
                features = getattr(model, "feature_names_in_", None)
                if features is not None:
                    return model, list(features)
            except Exception:
                continue
    return None, None


@st.cache_data(show_spinner=False)
def maintenance_assessment(position, risk_path, risk_modified):
    """
    Run the existing maintenance model on ONE verified record of the
    maintenance dataset. Returns a dict, or {"status": "unavailable"}.
    """
    model, features = load_maintenance_model()
    risk, _, _ = load_dataset("risk")
    if model is None or risk is None or position < 0 or position >= len(risk):
        return {"status": "unavailable"}
    if any(feature not in risk.columns for feature in features):
        return {"status": "unavailable"}

    row = risk.iloc[[position]]
    try:
        label = clean_text(model.predict(row[features])[0]).title()
    except Exception:
        return {"status": "unavailable"}
    if not label:
        return {"status": "unavailable"}

    def flag(column, fallback):
        if column in risk.columns and pd.notna(row.iloc[0][column]):
            return bool(row.iloc[0][column])
        return fallback

    age_col = find_col(risk, ["vehicle_age"])
    km_col = find_col(risk, FIELD_CANDIDATES["km"])
    fit_col = find_col(risk, ["fitness_certificate"])
    age = pd.to_numeric(row.iloc[0][age_col], errors="coerce") if age_col else np.nan
    kms = pd.to_numeric(row.iloc[0][km_col], errors="coerce") if km_col else np.nan
    fitness = clean_text(row.iloc[0][fit_col]) if fit_col else ""

    recorded_col = find_col(risk, ["maintenance_risk", "risk_category", "risk_level"])
    recorded = clean_text(row.iloc[0][recorded_col]).title() if recorded_col else ""

    return {
        "status": "ok",
        "label": label,
        "recorded": recorded or None,
        "age": None if pd.isna(age) else int(age),
        "kms": None if pd.isna(kms) else float(kms),
        "fitness": fitness,
        "age_flag": flag("age_flag", None if pd.isna(age) else bool(age >= 10)),
        "km_flag": flag("mileage_flag", None if pd.isna(kms) else bool(kms >= 100000)),
        "fit_flag": flag("fitness_flag", None if not fitness else fitness.lower() == "false"),
    }


# ---------------- price model (existing pipeline) ----------------
@st.cache_resource(show_spinner=False)
def load_price_resources():
    try:
        if not PRICE_MODEL_PATH.exists() or not PRICE_FEATURES_PATH.exists():
            return None, None
        return joblib.load(PRICE_MODEL_PATH), list(joblib.load(PRICE_FEATURES_PATH))
    except Exception:
        return None, None


@st.cache_data(show_spinner=False)
def load_engineered(path_str, modified):
    frame = pd.read_csv(path_str)
    frame.columns = [str(c).strip() for c in frame.columns]
    return frame


def _identity_pairs(used, engineered):
    """(used column, engineered column, is_numeric) for fields present in both."""
    pairs = []
    for field in ("price", "name", "year", "km"):
        used_col = find_col(used, FIELD_CANDIDATES[field])
        eng_col = find_col(engineered, FIELD_CANDIDATES[field])
        if used_col and eng_col:
            pairs.append((field, used_col, eng_col, field != "name"))
    return pairs


def dataset_alignment(used, engineered):
    """
    True only when both files describe the same cars in the same order.
    The price column must match on EVERY row. Any other shared identity field
    that is stored in the same form in both files must also match on every row;
    a field that is clearly stored differently (for example scaled values in
    the engineered file) is not comparable and is skipped.
    """
    pairs = _identity_pairs(used, engineered)
    if not any(p[0] == "price" for p in pairs) or len(used) != len(engineered):
        return False
    for field, used_col, eng_col, is_numeric in pairs:
        if is_numeric:
            a = pd.to_numeric(used[used_col], errors="coerce").to_numpy(dtype=float)
            b = pd.to_numeric(engineered[eng_col], errors="coerce").to_numpy(dtype=float)
            agree = np.isclose(a, b, rtol=1e-5, atol=0.01) | (np.isnan(a) & np.isnan(b))
        else:
            a = used[used_col].astype(str).str.strip().str.casefold().to_numpy()
            b = engineered[eng_col].astype(str).str.strip().str.casefold().to_numpy()
            agree = a == b
        share = float(agree.mean()) if len(agree) else 0.0
        if field == "price":
            if not agree.all():
                return False
        elif share >= 0.995 and not agree.all():
            return False
    return True


@st.cache_data(show_spinner=False)
def estimate_market_value(index, used_path, used_modified, eng_modified, model_modified):
    """
    AI estimate from the EXISTING gradient-boosting price model on the matching
    feature-engineered row. A record is only used when it is verified to be the
    same car (tolerant numeric and case-insensitive text checks).
    """
    model, features = load_price_resources()
    if model is None or not features:
        return {"status": "unavailable", "reason": "model"}
    if not ENGINEERED_DATA_PATH.exists():
        return {"status": "unavailable", "reason": "data"}

    used, _, _ = load_dataset("used")
    if used is None or index not in used.index:
        return {"status": "unavailable", "reason": "data"}
    try:
        engineered = load_engineered(str(ENGINEERED_DATA_PATH), eng_modified)
    except Exception:
        return {"status": "unavailable", "reason": "data"}

    if any(feature not in engineered.columns for feature in features):
        return {"status": "unavailable", "reason": "data"}

    position = used.index.get_loc(index)
    if isinstance(position, slice) or not isinstance(position, (int, np.integer)):
        return {"status": "unavailable", "reason": "match"}
    position = int(position)
    if position >= len(engineered):
        return {"status": "unavailable", "reason": "match"}

    # Reliable link between browse record and engineered row.
    if not dataset_alignment(used, engineered):
        pairs = _identity_pairs(used, engineered)
        has_price = any(p[0] == "price" for p in pairs)
        others = [p for p in pairs if p[0] != "price"]
        record_ok = has_price and bool(others) and all(
            same_value(used.iloc[position][u], engineered.iloc[position][e], numeric_field=n)
            for _f, u, e, n in pairs
        )
        if not record_ok:
            return {"status": "unavailable", "reason": "match"}

    try:
        model_input = engineered.iloc[[position]][features].apply(pd.to_numeric, errors="coerce")
        if model_input.isna().any().any():
            return {"status": "unavailable", "reason": "inputs"}
        value = float(model.predict(model_input)[0])
    except Exception:
        return {"status": "unavailable", "reason": "model"}

    if not np.isfinite(value) or value <= 0:
        return {"status": "unavailable", "reason": "model"}
    return {"status": "ok", "value": value}


# ============================================================
# MARKET ANALYSIS  (all from real dataset records)
# ============================================================
def comparable_group(market, index, vehicle):
    """Cars similar in fuel, age and mileage (same rules as the previous page)."""
    pool = market[market["price"].notna() & market["year"].notna()].copy()
    pool = pool[pool.index != index]
    if pool.empty:
        return pool

    group = pool
    fuel_key = vehicle["fuel"].strip().casefold()
    if fuel_key:
        same_fuel = group[group["fuel_key"] == fuel_key]
        if not same_fuel.empty:
            group = same_fuel

    age = vehicle["age"]
    if age is not None and not group.empty:
        close = group[(group["age"] - age).abs() <= 2]
        if len(close) >= 3:
            group = close
        else:
            wider = group[(group["age"] - age).abs() <= 4]
            if len(wider) >= 3:
                group = wider

    kms = vehicle["km"]
    if kms is not None and not group.empty and group["km"].notna().any():
        similar_km = group[group["km"].isna() | group["km"].between(max(0, kms * 0.5), kms * 1.5)]
        if len(similar_km) >= 3:
            group = similar_km

    if len(group) < 3:
        broader = pool
        if fuel_key:
            same_fuel = broader[broader["fuel_key"] == fuel_key]
            if len(same_fuel) >= len(group):
                broader = same_fuel
        group = broader
    return group


def similar_cars(market, index, vehicle, count=4):
    """Real listings closest in age, price, mileage, fuel, body style and make."""
    pool = market[market["price"].notna() & market["year"].notna()]
    pool = pool[pool.index != index].copy()
    if pool.empty or vehicle["price"] is None:
        return pool.head(0)

    age = vehicle["age"] if vehicle["age"] is not None else float(pool["age"].median())
    price = vehicle["price"]
    kms = vehicle["km"] if vehicle["km"] is not None else float(pool["km"].median())

    distance = (pool["age"] - age).abs() / 4.0
    distance += (pool["price"] - price).abs() / max(price, 1.0) / 0.35
    distance += (pool["km"].fillna(kms) - kms).abs() / max(kms, 20000.0) * 0.5

    fuel_key = vehicle["fuel"].strip().casefold()
    body_key = vehicle["body"].strip().casefold()
    make_key = vehicle["make"].strip().casefold()
    model_key = vehicle["model"].strip().casefold()
    if fuel_key:
        distance += (pool["fuel_key"] != fuel_key) * 2.0
    if body_key:
        distance += (pool["body_key"] != body_key) * 1.0
    if make_key:
        distance += (pool["make_key"] != make_key) * 0.7
    if model_key:
        distance += (pool["model_key"] != model_key) * 0.3

    pool["_distance"] = distance
    return pool.sort_values("_distance").head(count)


def typical_by_age(market, vehicle, offsets=(0, 1, 2, 3)):
    """Median listed price of comparable cars at this age and at older ages."""
    if vehicle["age"] is None:
        return []
    pool = market[market["price"].notna() & market["age"].notna()]
    fuel_key = vehicle["fuel"].strip().casefold()
    if fuel_key:
        same_fuel = pool[pool["fuel_key"] == fuel_key]
        if len(same_fuel) >= 60:
            pool = same_fuel
    body_key = vehicle["body"].strip().casefold()
    if body_key:
        same_body = pool[pool["body_key"] == body_key]
        if len(same_body) >= 60:
            pool = same_body

    rows, base = [], None
    for offset in offsets:
        target = vehicle["age"] + offset
        subset = pool[pool["age"] == target]
        if len(subset) >= 8:
            median = float(subset["price"].median())
            if offset == 0:
                base = median
            rows.append({"offset": offset, "age": int(target), "median": median, "count": int(len(subset))})
        else:
            rows.append({"offset": offset, "age": int(target), "median": None, "count": int(len(subset))})
    for row in rows:
        row["change_pct"] = (
            (row["median"] - base) / base * 100 if base and row["median"] is not None and row["offset"] else None
        )
    return rows


def share_below(series, value):
    """Share of comparable cars with a LOWER value than this car (0-100)."""
    clean = series.dropna()
    if clean.empty or value is None:
        return None
    return float((clean < value).mean() * 100)


# ============================================================
# RECOMMENDATIONS  (general inspection advice, never diagnoses)
# ============================================================
def build_recommendations(vehicle, assessment):
    age, kms = vehicle["age"], vehicle["km"]
    fuel = vehicle["fuel"].casefold()
    trans = vehicle["trans"].casefold()
    owners = vehicle["owners"]
    fitness = (assessment or {}).get("fitness") or vehicle["fitness"]

    older = age is not None and age >= 8
    high_km = kms is not None and kms >= 100000
    mid_km = kms is not None and kms >= 50000
    items = []

    def add(icon, title, text, priority):
        items.append({"icon": icon, "title": title, "text": text, "priority": bool(priority)})

    add("📘", "Verify the service history",
        "Ask for the service book and bills, and check that the dates and odometer readings fit together. "
        "Missing records are a reason to inspect more carefully.",
        older or high_km)

    if "electric" in fuel:
        add("🔋", "Battery health report",
            "For an electric car, ask for a battery state-of-health report and the charging history, and check the "
            "warranty status of the battery.", True)
    else:
        add("🔧", "Engine and fluids",
            "Look for oil leaks, smoke, rough idling or unusual noise, and check the condition of engine oil and coolant."
            + (" Older engines deserve a closer look." if older or high_km else ""),
            older or high_km)

    add("🛑", "Brakes and tyres",
        "Check brake pad and disc wear and look at tyre tread, age and uneven wear. "
        + ("At this mileage these wear parts are often due for replacement." if mid_km else
           "Uneven tyre wear can hint at alignment or suspension issues."),
        mid_km)

    if "electric" not in fuel:
        add("🔋", "Battery and electricals",
            "Check how readily the car starts, the battery age, and that lights, wipers, windows and warning indicators "
            "all work normally.", age is not None and age >= 5)

    add("🚗", "Suspension and steering",
        "On a test drive, listen for knocking over bumps and watch for vibration or pulling in the steering.",
        older or (kms is not None and kms >= 80000))

    if "automatic" in trans:
        add("⚙️", "Automatic gearbox",
            "Shifts should be smooth with no jerks or delay. Ask whether the transmission fluid has ever been changed.",
            high_km or older)
    elif "manual" in trans:
        add("⚙️", "Clutch and gearbox",
            "Check that the clutch bites smoothly, gears engage without grinding, and there is no slipping under load.",
            high_km or older)

    if "cng" in fuel or "lpg" in fuel:
        add("⛽", "Gas kit and cylinder",
            "Ask for the gas-kit fitment papers and cylinder test certificate, and check for leaks around the kit.", True)

    fitness_key = fitness.strip().casefold()
    if fitness_key == "false":
        add("📄", "Fitness certificate",
            "No fitness certificate is recorded for this car. Ask the seller about its current status before you decide.", True)
    elif fitness_key == "unknown" or not fitness_key:
        add("📄", "Fitness certificate",
            "The fitness certificate status is not confirmed in the listing. Ask the seller for the certificate.", True)
    else:
        add("📄", "Fitness certificate",
            "A certificate is recorded in the listing. Check that it is valid and matches the car.", False)

    if owners is not None and owners >= 2:
        add("🧾", "Ownership history",
            f"This is listed as a {ordinal_owner(owners) or 'multi-owner'} car. Ask why it is being sold and confirm "
            "the ownership transfer papers.", False)
    return items


SELLER_QUESTIONS = [
    "Can I see the complete service history and the bills?",
    "Has the car ever been in an accident, flooded, or repainted after damage?",
    "Which major parts have been replaced (clutch, battery, tyres, suspension)?",
    "Is the odometer reading supported by the service records?",
    "Are the registration, insurance and fitness papers valid, and are there any pending challans or loans?",
    "Why are you selling, and may I take it to my own mechanic for an inspection?",
]

RISK_COPY = {
    "Low": ("Routine care",
            "This car falls in the lower maintenance-risk group based on the details we hold. "
            "That is a good sign, but it is not a guarantee of its mechanical condition."),
    "Moderate": ("Inspect before deciding",
                 "Some factors on record deserve extra attention. Review the service history and arrange a "
                 "pre-purchase inspection before you commit."),
    "High": ("Get a mechanic's inspection",
             "Several factors on record point to a higher chance of upcoming maintenance. Have a qualified mechanic "
             "inspect the car before you commit."),
}

INSPECTION_POINTS = [
    ("Engine and drive", "🔧", [
        "No unusual engine noise, smoke or visible leaks",
        "The car starts smoothly when cold",
        "Gears and clutch feel normal during a test drive",
    ]),
    ("Brakes", "🛑", ["Brakes respond smoothly without pulling or grinding"]),
    ("Tyres", "🛞", ["Tyres have even tread and no visible damage"]),
    ("Battery and electricals", "🔋", [
        "The car starts readily and the battery age is known",
        "All seat belts, lights and warning indicators work",
    ]),
    ("Suspension and steering", "🚗", ["Steering and suspension have no unusual vibration or knocking"]),
    ("Service history", "📘", [
        "Service records and odometer history are consistent",
        "Accident, flood and major-repair history discussed",
    ]),
    ("Fitness and paperwork", "📄", [
        "Fitness certificate is valid",
        "Registration, insurance and ownership documents verified",
        "Any pending challans or finance dues checked",
    ]),
]

SELLER_READINESS = [
    "Service history and bills are organised",
    "Registration and insurance documents are ready",
    "Car has been cleaned and photographed",
    "Known repairs or issues have been reviewed",
    "Comparable prices have been reviewed",
    "Safe payment and ownership transfer are planned",
]



# ============================================================
# IMAGES — LOCAL FIRST, EXISTING UNSPLASH API AS FALLBACK
# ============================================================

@st.cache_data(show_spinner=False)
def image_data_uri(path_str, modified):
    path = Path(path_str)
    mime = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(path.suffix.lower(), "image/jpeg")

    return (
        f"data:{mime};base64,"
        f"{base64.b64encode(path.read_bytes()).decode()}"
    )




# ============================================================
# IMAGES — LOCAL FIRST, EXISTING UNSPLASH API AS FALLBACK
# ============================================================

@st.cache_data(ttl=3600, show_spinner=False)
def find_online_car_image(model_name, access_key):
    """Return a direct Unsplash image URL for a car."""

    if not access_key or not model_name:
        return None

    queries = [
        f"{model_name} car",
        f"{model_name} automobile",
    ]

    for query in queries:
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
                timeout=15,
            )

            if response.status_code != 200:
                continue

            results = response.json().get("results", [])

            if not results:
                continue

            model_words = set(
                re.findall(r"[a-z0-9]+", model_name.lower())
            )

            def score_photo(photo):
                description = " ".join([
                    photo.get("alt_description") or "",
                    photo.get("description") or "",
                    " ".join(
                        tag.get("title", "")
                        for tag in photo.get("tags", [])
                    ),
                ]).lower()

                return sum(
                    1 for word in model_words
                    if len(word) > 2 and word in description
                )

            best_photo = max(results, key=score_photo)

            image_url = best_photo.get("urls", {}).get("regular")

            if image_url and image_url.startswith("https://"):
                return {
                    "url": image_url,
                    "photographer": best_photo.get(
                        "user", {}
                    ).get("name", "Unsplash"),
                    "photo_url": best_photo.get(
                        "links", {}
                    ).get("html", "https://unsplash.com"),
                }

        except requests.RequestException:
            continue
        except (ValueError, KeyError, TypeError):
            continue

    return None


def car_image_html(car_name):
    """Return local image or direct Unsplash image HTML."""

    car_name = clean_text(car_name)

    if not car_name:
        return CAR_PLACEHOLDER_SVG

    slug = re.sub(
        r"[^a-z0-9]+", "_", car_name.lower()
    ).strip("_")

    # 1. Local image first
    for extension in (".jpg", ".jpeg", ".png", ".webp"):
        candidate = IMAGES_DIR / f"{slug}{extension}"

        if candidate.is_file():
            try:
                mime = {
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".png": "image/png",
                    ".webp": "image/webp",
                }.get(candidate.suffix.lower(), "image/jpeg")

                encoded = base64.b64encode(
                    candidate.read_bytes()
                ).decode("utf-8")

                return (
                    f'<img src="data:{mime};base64,{encoded}" '
                    f'alt="{E(car_name)}">'
                )

            except OSError:
                continue

    # 2. Existing Unsplash API
    photo = find_online_car_image(
        car_name,
        UNSPLASH_ACCESS_KEY
    )

    if not photo:
        return CAR_PLACEHOLDER_SVG

    image_url = E(photo["url"])
    photo_url = E(photo["photo_url"])
    photographer = E(photo["photographer"])

    return f"""
        <img
            src="{image_url}"
            alt="{E(car_name)}"
            loading="lazy"
            referrerpolicy="no-referrer"
            style="width:100%;height:100%;object-fit:cover;display:block;"
        >
        <a href="{photo_url}"
           target="_blank"
           rel="noopener noreferrer"
           style="
               position:absolute;
               bottom:5px;
               right:7px;
               font-size:9px;
               color:white;
               background:rgba(0,0,0,.55);
               padding:3px 6px;
               border-radius:5px;
               text-decoration:none;
           ">
           Photo: {photographer}
        </a>
    """


CAR_PLACEHOLDER_SVG = flat("""
<svg viewBox="0 0 200 110" width="150" height="82" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Car">
<path d="M22 70 L28 52 Q31 44 40 42 L72 40 Q84 28 104 28 L132 28 Q146 30 156 44 L176 52 Q184 56 184 66 L184 76 L22 76 Z"
 fill="none" stroke="#087A65" stroke-width="4" stroke-linejoin="round"/>
<path d="M62 42 L74 33 L104 33 L104 42 Z M110 33 L130 33 L142 42 L110 42 Z" fill="#CFE3DA"/>
<circle cx="56" cy="78" r="12" fill="#064E43"/><circle cx="150" cy="78" r="12" fill="#064E43"/>
<circle cx="56" cy="78" r="5" fill="#EEF3EC"/><circle cx="150" cy="78" r="5" fill="#EEF3EC"/>
</svg>
""")

HERO_ART_SVG = flat("""
<svg class="aai-hero-art" viewBox="0 0 640 380" xmlns="http://www.w3.org/2000/svg" role="img"
 aria-label="Car with an open bonnet and a protection shield">
<defs>
<linearGradient id="aaiBody" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#8A9AA3"/><stop offset=".5" stop-color="#55656E"/><stop offset="1" stop-color="#2E3A41"/></linearGradient>
<linearGradient id="aaiGlass" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#C9D8DF"/><stop offset="1" stop-color="#7F939D"/></linearGradient>
<linearGradient id="aaiShield" x1="0" y1="0" x2="1" y2="1">
<stop offset="0" stop-color="#0E8A72"/><stop offset="1" stop-color="#064E43"/></linearGradient>
<radialGradient id="aaiGlow" cx=".5" cy=".5" r=".5">
<stop offset="0" stop-color="#FFFFFF" stop-opacity=".95"/><stop offset="1" stop-color="#CFE3DA" stop-opacity="0"/></radialGradient>
</defs>
<ellipse cx="330" cy="200" rx="310" ry="175" fill="url(#aaiGlow)"/>
<ellipse cx="318" cy="322" rx="275" ry="15" fill="#064E43" opacity=".16"/>
<path d="M436 194 L572 104 L584 122 L448 208 Z" fill="#6D7E87" stroke="#2E3A41" stroke-width="2"/>
<path d="M444 200 L572 116 L578 124 L450 208 Z" fill="#26323A"/>
<path d="M436 196 L522 232 L508 246 L430 216 Z" fill="#1B2428"/>
<path d="M48 296 L48 262 Q50 238 84 232 L176 216 Q214 168 292 164 L392 164 Q424 166 440 192
 L486 226 Q520 234 540 258 L548 292 Q548 300 540 300 L516 300 A46 46 0 0 0 424 300
 L216 300 A46 46 0 0 0 124 300 L60 300 Q48 300 48 296 Z" fill="url(#aaiBody)" stroke="#2E3A41" stroke-width="2"/>
<path d="M200 214 Q228 178 292 173 L388 173 Q410 175 428 196 Z" fill="url(#aaiGlass)" stroke="#2E3A41" stroke-width="2"/>
<path d="M332 173 L332 214" stroke="#2E3A41" stroke-width="3"/>
<path d="M84 250 L520 252" stroke="#D9BC82" stroke-width="2.5" opacity=".9"/>
<path d="M350 240 L384 240" stroke="#2E3A41" stroke-width="4" stroke-linecap="round"/>
<path d="M56 246 L72 244 L72 258 L56 260 Z" fill="#C0463F"/>
<path d="M508 246 L538 258 L534 268 L506 262 Z" fill="#EEF4F6" stroke="#2E3A41" stroke-width="1.5"/>
<path d="M530 272 L548 282 L548 292 L526 290 Z" fill="#1B2428"/>
<g><circle cx="170" cy="300" r="44" fill="#1A2126"/><circle cx="170" cy="300" r="27" fill="#C7D0D4"/>
<circle cx="170" cy="300" r="7" fill="#55656E"/>
<path d="M170 273 V327 M143 300 H197 M151 281 L189 319 M189 281 L151 319" stroke="#55656E" stroke-width="3"/></g>
<g><circle cx="470" cy="300" r="44" fill="#1A2126"/><circle cx="470" cy="300" r="27" fill="#C7D0D4"/>
<circle cx="470" cy="300" r="7" fill="#55656E"/>
<path d="M470 273 V327 M443 300 H497 M451 281 L489 319 M489 281 L451 319" stroke="#55656E" stroke-width="3"/></g>
<path d="M540 150 L612 178 V250 C612 304 576 340 540 356 C504 340 468 304 468 250 V178 Z"
 fill="#FFFFFF" opacity=".96"/>
<path d="M540 162 L600 186 V248 C600 294 570 326 540 340 C510 326 480 294 480 248 V186 Z" fill="url(#aaiShield)"/>
<path d="M540 162 L540 340 C510 326 480 294 480 248 V186 Z" fill="#FFFFFF" opacity=".10"/>
<path d="M540 150 L612 178 V250 C612 304 576 340 540 356 C504 340 468 304 468 250 V178 Z"
 fill="none" stroke="#D9BC82" stroke-width="3"/>
<path d="M505 252 L531 280 L580 216" fill="none" stroke="#FFFFFF" stroke-width="18"
 stroke-linecap="round" stroke-linejoin="round"/>
</svg>
""")

TICK_SVG = flat("""
<svg width="20" height="20" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
<path d="M5 12.5 L10 17.5 L19 7" stroke="#FFFFFF" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
""")


# ============================================================
# SECTION HELPERS
# ============================================================
def sec(title, subtitle="", anchor=None):
    st.header(title, anchor=anchor, divider=False)
    if subtitle:
        st.caption(subtitle)


def hero(has_vehicle):
    target = "aai-health" if has_vehicle else "aai-car"
    points = [
        "Maintenance Risk Check",
        "Resale Price Estimate",
        "7-Point Health Checklist",
        "Depreciation Insights",
    ]
    items = "".join(f'<li><span class="aai-tick">{TICK_SVG}</span>{E(p)}</li>' for p in points)
    with st.container(key="aai_hero"):
        left, right = st.columns([1.05, 1], vertical_alignment="center", gap="large")
        with left:
            render(f"""
                <h1 class="aai-hero-title">Car Care &amp; Maintenance</h1>
                <p class="aai-hero-sub">Keep your car healthy and get the best resale value</p>
                <ul class="aai-hero-list">{items}</ul>
                <a class="aai-cta" href="#{target}">Check Now <span aria-hidden="true">→</span></a>
            """)
        with right:
            render(HERO_ART_SVG)


def empty_vehicle_state():
    render("""
        <div class="aai-empty">
        <div style="font-size:46px;">🚘</div>
        <h3>Choose a car to see its care and resale report</h3>
        <p>Pick a car from the list above, or browse our used cars and tap
        <b>Check Car Care</b> or <b>View Price AI</b> on the one you like. We will show its maintenance risk,
        what to inspect and what it is worth.</p>
        </div>
    """)
    with st.container(key="aai_empty_actions"):
        c1, c2, c3 = st.columns([1, 1, 1])
        with c2:
            if st.button("Browse Used Cars", type="primary", use_container_width=True, key="care_empty_browse"):
                go_to_page("browse")


def stat(label, value):
    return f'<div class="aai-stat"><div class="aai-stat-label">{E(label)}</div><div class="aai-stat-value">{E(str(value))}</div></div>'


# ============================================================
# LOAD DATA
# ============================================================
used_path = locate("used")
risk_path = locate("risk")
used_stamp, risk_stamp = _mtime(used_path), _mtime(risk_path)

market = prepare_market(str(used_path), used_stamp) if used_path else None

if market is None or market.empty:
    hero(has_vehicle=False)
    render("""
        <div class="aai-empty"><div style="font-size:42px;">🛠️</div>
        <h3>Car care information is temporarily unavailable</h3>
        <p>Please try again later or contact the application administrator.</p></div>
    """)
    footer()
    st.stop()

ss = st.session_state


# ============================================================
# SELECTED VEHICLE  (selected_car_record is shared with Browse / Compare / Price)
# ============================================================
def switch_vehicle(index, path_str, stamp):
    """Make `index` the selected car everywhere (this page and the shared key)."""
    ss["care_vehicle"] = int(index)
    ss["selected_car_record"] = int(index)
    ss["_care_last_incoming"] = int(index)
    _labels, _l2i, i2l = car_options(path_str, stamp)
    if int(index) in i2l:
        ss["care_picker"] = i2l[int(index)]


def on_pick(path_str, stamp):
    _labels, l2i, _i2l = car_options(path_str, stamp)
    label = ss.get("care_picker")
    if label in l2i:
        switch_vehicle(l2i[label], path_str, stamp)
    elif label is None:
        ss.pop("care_vehicle", None)


valid_ids = set(market.index.tolist())

incoming = ss.get("selected_car_record")
try:
    incoming = int(incoming) if incoming is not None else None
except (TypeError, ValueError):
    incoming = None

# Adopt a car sent from another page only when it is NEW, so a car picked on
# this page is never forced back on the next rerun.
if incoming is not None and incoming != ss.get("_care_last_incoming"):
    ss["_care_last_incoming"] = incoming
    if incoming in valid_ids:
        ss["care_vehicle"] = incoming

selected = ss.get("care_vehicle")
if selected not in valid_ids:
    selected = None
    ss.pop("care_vehicle", None)

hero(has_vehicle=selected is not None)

# ---------------- car picker ----------------
sec("Your car", "Search any listed car. Cars you open from Browse, Compare or Price Intelligence appear here automatically.",
    anchor="aai-car")

labels, label_to_index, index_to_label = car_options(str(used_path), used_stamp)
if selected is not None:
    desired = index_to_label.get(selected)
    if desired and ss.get("care_picker") != desired:
        ss["care_picker"] = desired
elif ss.get("care_picker") not in label_to_index:
    ss.pop("care_picker", None)

st.selectbox(
    "Find a car",
    options=labels,
    index=None,
    placeholder="Type a car name, year, fuel or city…",
    key="care_picker",
    on_change=on_pick,
    args=(str(used_path), used_stamp),
    label_visibility="collapsed",
)

if selected is None:
    empty_vehicle_state()
    footer()
    st.stop()


# ============================================================
# BUILD THE SELECTED VEHICLE
# ============================================================
def number_or_none(value):
    return None if pd.isna(value) else float(value)


row = market.loc[selected]
vehicle = {
    "index": int(selected),
    "name": row["name"], "make": row["make"], "model": row["model"], "body": row["body"],
    "fuel": row["fuel"], "trans": row["trans"], "city": row["city"], "fitness": row["fitness"],
    "year": None if pd.isna(row["year"]) else int(row["year"]),
    "age": None if pd.isna(row["age"]) else int(row["age"]),
    "km": number_or_none(row["km"]),
    "price": number_or_none(row["price"]),
    "owners": number_or_none(row["owners"]),
    "owners_text": row["owners_text"],
}
car_title = pretty(vehicle["name"], "Selected car")

# ---------------- maintenance assessment (verified record only) ----------------
vehicle_map, map_report = ({}, {"reason": "no_risk_data"})
if risk_path:
    vehicle_map, map_report = get_vehicle_map(str(used_path), used_stamp, str(risk_path), risk_stamp)

risk_position = vehicle_map.get(selected)
assessment = {"status": "unavailable"}
health_reason = "match"
if not risk_path:
    health_reason = "data"
elif risk_position is not None:
    assessment = maintenance_assessment(int(risk_position), str(risk_path), risk_stamp)
    if assessment["status"] != "ok":
        health_reason = "model"
health_ok = assessment.get("status") == "ok"

# ---------------- AI estimate (existing price model) ----------------
estimate = estimate_market_value(
    int(selected), str(used_path), used_stamp,
    _mtime(ENGINEERED_DATA_PATH), _mtime(PRICE_MODEL_PATH),
)
estimate_ok = estimate.get("status") == "ok"
ai_value = estimate.get("value") if estimate_ok else None
if ai_value is not None:
    range_low = max(ai_value - PRICE_MODEL_TYPICAL_ERROR, 0.0)
    range_high = ai_value + PRICE_MODEL_TYPICAL_ERROR
else:
    range_low = range_high = None

# ---------------- comparable cars ----------------
group = comparable_group(market, int(selected), vehicle)
group_median = float(group["price"].median()) if not group.empty else None
group_low = float(group["price"].quantile(0.25)) if not group.empty else None
group_high = float(group["price"].quantile(0.75)) if not group.empty else None

fitness_raw = (assessment.get("fitness") if health_ok else "") or vehicle["fitness"]
fitness_key = clean_text(fitness_raw).strip().casefold()
fitness_label = {"true": "On record", "false": "Not on record"}.get(fitness_key, "Not confirmed")
owners_label = (ordinal_owner(vehicle["owners"]) or clean_text(vehicle["owners_text"])) or "Not available"

# ============================================================
# A. SELECTED VEHICLE OVERVIEW
# ============================================================
chips = []
if vehicle["year"]:
    chips.append(f'<span class="aai-chip">{vehicle["year"]}</span>')
for key in ("fuel", "trans", "body"):
    if vehicle[key]:
        chips.append(f'<span class="aai-chip">{E(pretty(vehicle[key]))}</span>')
if vehicle["city"]:
    chips.append(f'<span class="aai-chip gold">📍 {E(pretty(vehicle["city"]))}</span>')

stats_html = "".join([
    stat("Manufacturing year", vehicle["year"] if vehicle["year"] else "Not available"),
    stat("Vehicle age", f'{vehicle["age"]} years' if vehicle["age"] is not None else "Not available"),
    stat("Kilometres driven", format_kms(vehicle["km"])),
    stat("Fuel type", pretty(vehicle["fuel"])),
    stat("Transmission", pretty(vehicle["trans"])),
    stat("Ownership", owners_label),
    stat("Location", pretty(vehicle["city"])),
    stat("Fitness certificate", fitness_label),
])

value_note = (
    "Based on the car's age, mileage and specifications" if ai_value
    else "An AI estimate could not be confirmed for this listing"
)
value_panel = (
    '<div class="aai-value-panel">'
    '<div class="lbl">Listed price</div>'
    f'<div class="big">{E(rupees(vehicle["price"]))}</div>'
    '<hr>'
    '<div class="lbl">AI estimated market value</div>'
    f'<div class="big" style="font-size:1.55rem;">{E(rupees(ai_value)) if ai_value else "Not available"}</div>'
    f'<div class="sml">{E(value_note)}</div>'
    '</div>'
)

render(f"""
    <div class="aai-vehicle">
      <div class="aai-vehicle-img">{car_image_html(vehicle["name"])}</div>
      <div>
        <div class="aai-kicker">Selected vehicle</div>
        <h2 class="aai-vehicle-title">{E(car_title)}</h2>
        <div class="aai-chip-row">{"".join(chips)}</div>
        <div class="aai-stats">{stats_html}</div>
      </div>
      {value_panel}
    </div>
""")

# ============================================================
# B. AI MAINTENANCE HEALTH CHECK
# ============================================================
sec("Maintenance health check",
    "A data-based estimate of how much maintenance attention this car is likely to need.",
    anchor="aai-health")


def gauge_html(level):
    active = {"Low": 0, "Moderate": 1, "High": 2}.get(level, -1)
    classes = ["low", "mod", "high"]
    segments = "".join(
        f'<span class="seg {name}{" on" if i == active else ""}"></span>' for i, name in enumerate(classes)
    )
    return (
        '<div class="aai-gauge"><div class="aai-gauge-bar">' + segments + '</div>'
        '<div class="aai-gauge-labels"><span>Low</span><span>Moderate</span><span>High</span></div></div>'
    )


def factor_html(icon_class, symbol, title, text):
    return (
        f'<div class="aai-factor"><div class="aai-factor-icon {icon_class}">{symbol}</div>'
        f'<div><div class="aai-factor-title">{E(title)}</div><div class="aai-factor-text">{E(text)}</div></div></div>'
    )


if health_ok:
    level = assessment["label"]
    headline, explanation = RISK_COPY.get(
        level,
        ("Professional check recommended",
         "Use this result as a prompt for further checks, not as a diagnosis."),
    )
    color = RISK_COLORS.get(level, FOREST)

    disagree = ""
    if assessment.get("recorded") and assessment["recorded"] != level:
        disagree = (
            '<div class="aai-note">Our records and the AI check differ slightly for this car. '
            'Treat it as a reason to inspect the car carefully rather than as a final rating.</div>'
        )

    left, right = st.columns([1.15, 1], gap="medium")
    with left:
        render(f"""
            <div class="aai-card">
              <div class="aai-kicker">Your car-care snapshot</div>
              <div class="aai-risk-title" style="color:{color};">{E(headline)}</div>
              <div style="font-weight:800;color:#10231F;">Maintenance risk level: <span style="color:{color};">{E(level)}</span></div>
              <p style="margin-top:8px;">{E(explanation)}</p>
              {gauge_html(level)}
              {disagree}
              <div class="aai-muted" style="margin-top:10px;">This is a data-based estimate. It is not a physical inspection
              and does not mean a fault has been found.</div>
            </div>
        """)
    with right:
        rows = []
        age_value, km_value = assessment.get("age"), assessment.get("kms")
        if assessment.get("age_flag") is None:
            rows.append(factor_html("info", "?", "Vehicle age", "Age is not available for this car."))
        elif assessment["age_flag"]:
            rows.append(factor_html("warn", "!", f"Vehicle age: {age_value} years", "Cars 10 years or older are flagged for closer attention."))
        else:
            rows.append(factor_html("ok", "✓", f"Vehicle age: {age_value} years", "Under 10 years old."))

        if assessment.get("km_flag") is None:
            rows.append(factor_html("info", "?", "Kilometres driven", "Mileage is not available for this car."))
        elif assessment["km_flag"]:
            rows.append(factor_html("warn", "!", f"Kilometres driven: {format_kms(km_value)}", "1,00,000 km or more is treated as high mileage."))
        else:
            rows.append(factor_html("ok", "✓", f"Kilometres driven: {format_kms(km_value)}", "Below 1,00,000 km."))

        if assessment.get("fit_flag") is True:
            rows.append(factor_html("warn", "!", "Fitness certificate: not on record", "Ask the seller about the certificate status."))
        elif fitness_key == "true":
            rows.append(factor_html("ok", "✓", "Fitness certificate: on record", "Check that it is valid and matches the car."))
        else:
            rows.append(factor_html("info", "?", "Fitness certificate: not confirmed", "The listing does not confirm the certificate."))

        render(f"""
            <div class="aai-card">
              <div class="aai-kicker">What influenced this result</div>
              {"".join(rows)}
            </div>
        """)
else:
    messages = {
        "match": "We could not confidently match this listing to its maintenance record, so we are not showing a risk "
                 "rating. We would rather show nothing than risk showing you another car's result.",
        "model": "The maintenance check is temporarily unavailable. The inspection advice and checklist below still apply.",
        "data": "The maintenance check is temporarily unavailable. The inspection advice and checklist below still apply.",
    }
    render(f"""
        <div class="aai-card"><div class="aai-kicker">Maintenance health check</div>
        <div class="aai-risk-title" style="color:{MUTED};">Rating not available</div>
        <p>{E(messages.get(health_reason, messages["model"]))}</p></div>
    """)

# ============================================================
# C. MAINTENANCE RECOMMENDATIONS
# ============================================================
sec("What to check before you decide",
    "Practical inspection advice for this car's age, mileage and records.", anchor="aai-reco")
render("""
    <div class="aai-note"><b>General inspection advice, not a diagnosis.</b> These are things worth checking on a car
    like this. They do not mean any fault has been found.</div>
""")

recommendations = build_recommendations(vehicle, assessment if health_ok else None)
ordered = sorted(recommendations, key=lambda item: not item["priority"])
cards = "".join(
    '<div class="aai-reco"><div class="aai-reco-head">'
    f'<span class="aai-reco-icon">{item["icon"]}</span>'
    f'<span class="aai-reco-title">{E(item["title"])}</span>'
    f'<span class="aai-badge {"priority" if item["priority"] else "routine"}">'
    f'{"PRIORITY CHECK" if item["priority"] else "ROUTINE CHECK"}</span></div>'
    f'<div class="aai-reco-text">{E(item["text"])}</div></div>'
    for item in ordered
)
render(f'<div class="aai-reco-grid">{cards}</div>')

with st.expander("Questions to ask the seller"):
    for question in SELLER_QUESTIONS:
        st.markdown(f"- {question}")

# ============================================================
# D. RESALE PRICE ESTIMATION
# ============================================================
sec("Value and resale estimate",
    "What a car like this is worth today, and how its listed price compares.", anchor="aai-resale")

reason_text = {
    "match": "We could not confirm this listing against the price model's records, so no AI estimate is shown.",
    "inputs": "Some details needed for the AI estimate are missing for this listing.",
}.get(estimate.get("reason"), "The AI estimate is temporarily unavailable.")

listed = vehicle["price"]
verdict_class, verdict_text = "neutral", ""
if ai_value and listed:
    diff = listed - ai_value
    pct = diff / ai_value * 100
    if pct > DEAL_THRESHOLD_PCT:
        verdict_class = "watch"
        verdict_text = (f"Listed {rupees(abs(diff))} ({abs(pct):.1f}%) above the AI estimate. "
                        "There may be room to negotiate.")
    elif pct < -DEAL_THRESHOLD_PCT:
        verdict_class = "good"
        verdict_text = (f"Listed {rupees(abs(diff))} ({abs(pct):.1f}%) below the AI estimate. "
                        "Check the condition and paperwork carefully, because unusually low prices deserve a closer look.")
    else:
        verdict_class = "good"
        verdict_text = "The listed price is very close to the AI estimate."
elif group_median and listed:
    pct = (listed - group_median) / group_median * 100
    verdict_text = (f"The listed price is {abs(pct):.0f}% {'above' if pct > 0 else 'below'} the typical price of similar cars."
                    if abs(pct) >= 5 else "The listed price is close to the typical price of similar cars.")

metric_cards = [
    ('accent', "AI estimated market value",
     rupees(ai_value) if ai_value else "Not available",
     "What a car like this typically sells for today" if ai_value else reason_text),
    ('', "Indicative price range",
     f"{rupees(range_low)} – {rupees(range_high)}" if ai_value else "Not available",
     "Estimate plus or minus the typical model error" if ai_value else "Shown when an AI estimate is available"),
    ('gold', "Listed price", rupees(listed), "The price this car is listed at"),
    ('', "Similar cars' typical price",
     rupees(group_median) if group_median else "Not available",
     (f"Middle half: {rupees(group_low)} – {rupees(group_high)} · {len(group):,} similar cars"
      if group_median else "Not enough similar cars to compare")),
]
render('<div class="aai-metric-grid">' + "".join(
    f'<div class="aai-metric {css}"><div class="lbl">{E(label)}</div>'
    f'<div class="val">{E(value)}</div><div class="sub">{E(sub)}</div></div>'
    for css, label, value, sub in metric_cards
) + '</div>')
if verdict_text:
    render(f'<div class="aai-verdict {verdict_class}">{E(verdict_text)}</div>')
st.caption("Estimates are indicative. Actual offers vary with condition, service history, location and demand. "
           "The AI estimate shows today's market value, not a forecast of a future resale price.")

# ---------------- factors affecting value ----------------
st.markdown("#### How this car compares with similar cars")
factor_rows = []
if not group.empty:
    if vehicle["age"] is not None and group["age"].notna().any():
        pct_value = float((group["age"] > vehicle["age"]).mean() * 100)
        factor_rows.append(("Age", pct_value, f"Newer than {pct_value:.0f}% of similar cars"))
    if vehicle["km"] is not None and group["km"].notna().any():
        pct_value = float((group["km"] > vehicle["km"]).mean() * 100)
        factor_rows.append(("Kilometres driven", pct_value, f"Driven less than {pct_value:.0f}% of similar cars"))
    if vehicle["owners"] is not None and group["owners"].notna().any():
        pct_value = float((group["owners"] > vehicle["owners"]).mean() * 100)
        factor_rows.append(("Owners", pct_value, f"Fewer owners than {pct_value:.0f}% of similar cars"))
    if listed:
        pct_value = share_below(group["price"], listed)
        if pct_value is not None:
            factor_rows.append(("Listed price", pct_value, f"Priced higher than {pct_value:.0f}% of similar cars"))

if factor_rows:
    render('<div class="aai-card">' + "".join(
        f'<div class="aai-compare-row"><div class="aai-compare-label">{E(label)}</div>'
        f'<div class="aai-track"><span style="left:{max(4, min(96, pct_value)):.0f}%;"></span></div>'
        f'<div class="aai-compare-text">{E(text)}</div></div>'
        for label, pct_value, text in factor_rows
    ) + '<div class="aai-muted" style="margin-top:10px;">Age, mileage, owner count and condition are the main things buyers weigh.</div></div>')
else:
    st.info("There are not enough similar cars to compare this car's age, mileage and price.")


# ============================================================
# F. SIMILAR CARS
# ============================================================
sec("Similar cars you may like",
    "Real listings close to this car in age, price, mileage and body style.", anchor="aai-similar")
similar = similar_cars(market, int(selected), vehicle, count=4)
if similar.empty:
    st.info("There are no similar listings to show for this car.")
else:
    sim_columns = st.columns(len(similar), gap="medium")
    for column, (sim_index, sim) in zip(sim_columns, similar.iterrows()):
        with column:
            meta_bits = [
                str(int(sim["year"])) if pd.notna(sim["year"]) else "",
                format_kms(sim["km"]) if pd.notna(sim["km"]) else "",
                pretty(sim["fuel"], ""),
                pretty(sim["trans"], ""),
            ]
            meta = " · ".join(bit for bit in meta_bits if bit)
            render(f"""
                <div class="aai-sim-card">
                  <div class="aai-sim-img">{car_image_html(sim["name"])}</div>
                  <div class="aai-sim-body">
                    <div class="aai-sim-name">{E(pretty(sim["name"], "Used car"))}</div>
                    <div class="aai-sim-price">{E(rupees(sim["price"]))}</div>
                    <div class="aai-sim-meta">{E(meta)}</div>
                    <div class="aai-sim-meta">📍 {E(pretty(sim["city"], "Location not listed"))}</div>
                  </div>
                </div>
            """)
            st.button(
                "Check this car", key=f"care_sim_{int(sim_index)}", use_container_width=True,
                on_click=switch_vehicle, args=(int(sim_index), str(used_path), used_stamp),
            )

# ============================================================
# G. VEHICLE READINESS CHECKLIST  (your answers, not verified results)
# ============================================================
sec("7-point health checklist",
    "Use it during a test drive or inspection. Tick each point once you have checked it yourself or confirmed it with a mechanic.",
    anchor="aai-checklist")
render("""
    <div class="aai-note"><b>These are your own answers.</b> Nothing ticked here is a verified inspection result, and an
    unticked point means <i>not checked yet</i>, not faulty. Items marked <b>From listing</b> come from the car's
    listing details.</div>
""")

listing_chips = {
    "Engine and drive": f"From listing: {vehicle['age']} years old" if vehicle["age"] is not None else "",
    "Brakes": "Higher mileage: check closely" if vehicle["km"] is not None and vehicle["km"] >= 50000 else "",
    "Tyres": "Higher mileage: check closely" if vehicle["km"] is not None and vehicle["km"] >= 50000 else "",
    "Service history": f"From listing: {format_kms(vehicle['km'])}" if vehicle["km"] is not None else "",
    "Fitness and paperwork": f"From listing: certificate {fitness_label.lower()}",
}

left_points, right_points = st.columns(2, gap="large")
point_results = []
for number, (title, icon, items) in enumerate(INSPECTION_POINTS, start=1):
    target_column = left_points if number <= 4 else right_points
    with target_column:
        chip = listing_chips.get(title, "")
        chip_html = f'<span class="aai-listing-chip">{E(chip)}</span>' if chip else ""
        render(f'<div class="aai-point-head"><div class="aai-point-no">{number}</div>'
               f'<div class="aai-point-title">{icon} {E(title)}</div>{chip_html}</div>')
        ticks = [st.checkbox(item, key=f"care_chk_{selected}_{number}_{i}") for i, item in enumerate(items)]
        point_results.append(all(ticks))

all_ticks = [bool(ss.get(f"care_chk_{selected}_{n}_{i}", False))
             for n, (_t, _i, its) in enumerate(INSPECTION_POINTS, start=1) for i in range(len(its))]
points_done = sum(point_results)
total_points = len(INSPECTION_POINTS)
st.progress(points_done / total_points,
            text=f"{points_done} of {total_points} points fully checked by you · {sum(all_ticks)} of {len(all_ticks)} individual checks")
if points_done == total_points:
    st.success("You have worked through every point. Keep your notes, and still consider an independent inspection before you pay.")
elif points_done >= 5:
    st.info("Good progress. Finish the remaining points before you decide.")
else:
    st.info("Several points are still unchecked. Do not treat unchecked points as passed.")
st.caption("A reminder tool only. It is not a mechanical certification or a replacement for a professional inspection.")

# ---------------- seller guidance (kept from the previous page) ----------------
with st.expander("Planning to sell this car? Preparation tips and checklist"):
    tips = []
    if vehicle["age"] is not None:
        if vehicle["age"] >= 8:
            tips.append("For an older car, keep recent service bills ready and consider a mechanic's inspection before listing.")
        elif vehicle["age"] >= 4:
            tips.append("Organise service records and make sure routine maintenance is up to date before showing the car.")
        else:
            tips.append("Keep purchase and service documents together and highlight the maintenance already done.")
    if vehicle["km"] is not None:
        if vehicle["km"] >= 100000:
            tips.append("Be ready to explain high-mileage upkeep with records. Buyers often ask about the clutch, suspension and engine.")
        elif vehicle["km"] >= 50000:
            tips.append("Keep records of scheduled servicing and any recent replacement of wear parts.")
        else:
            tips.append("Keep service and odometer records handy so buyers can see how the car was used.")
    if group_median and listed:
        if listed > group_median * 1.1:
            tips.append("The recorded price is above the typical price of similar cars. Be ready to explain the condition, features or history behind it.")
        elif listed < group_median * 0.9:
            tips.append("The recorded price is below the typical price of similar cars. Review the condition and features before setting an asking price.")
        else:
            tips.append("The recorded price is close to the typical price of similar cars. Use condition and service history to set a realistic ask.")
    tips += [
        "Clean the car and take clear photographs in good light before listing it.",
        "Describe known repairs honestly and keep registration, insurance and service papers ready.",
        "Agree on a safe payment and ownership-transfer process before handing over the car.",
    ]
    for tip in tips:
        st.markdown(f"- {tip}")

    st.markdown("**Selling readiness (your own progress)**")
    seller_ticks = [st.checkbox(item, key=f"care_sell_{selected}_{i}") for i, item in enumerate(SELLER_READINESS)]
    seller_done = sum(seller_ticks)
    st.progress(seller_done / len(SELLER_READINESS),
                text=f"{seller_done} of {len(SELLER_READINESS)} tasks completed · {round(seller_done / len(SELLER_READINESS) * 100)}% ready")
    st.caption("This shows your preparation progress. It does not guarantee a sale or a price.")
seller_done = sum(bool(ss.get(f"care_sell_{selected}_{i}", False)) for i in range(len(SELLER_READINESS)))

# ============================================================
# REPORT DOWNLOAD
# ============================================================
report = [
    "AI-AutoInsight - Car Care & Resale Report", "=" * 42, "",
    f"Car: {car_title}",
    f"Year: {vehicle['year'] or 'Not available'}   Age: {str(vehicle['age']) + ' years' if vehicle['age'] is not None else 'Not available'}",
    f"Kilometres driven: {format_kms(vehicle['km'])}",
    f"Fuel: {pretty(vehicle['fuel'])}   Transmission: {pretty(vehicle['trans'])}",
    f"Ownership: {owners_label}   Location: {pretty(vehicle['city'])}",
    f"Fitness certificate (from listing): {fitness_label}", "",
    "Maintenance health check", "-" * 24,
]
if health_ok:
    report.append(f"Maintenance risk level: {assessment['label']}")
    report.append("This is a data-based estimate, not an inspection.")
else:
    report.append("Maintenance risk level: not available for this listing")
report += ["", "Inspection advice (general, not a diagnosis)", "-" * 42]
report += [f"- {item['title']}: {item['text']}" for item in ordered]
report += ["", "Value and resale", "-" * 16,
           f"Listed price: {rupees(listed)}",
           f"AI estimated market value: {rupees(ai_value) if ai_value else 'Not available'}"]
if ai_value:
    report.append(f"Indicative range: {rupees(range_low)} to {rupees(range_high)}")
if group_median:
    report.append(f"Similar cars, typical price: {rupees(group_median)} "
                  f"(middle half {rupees(group_low)} to {rupees(group_high)}, {len(group)} cars)")
report += ["", "Your checklist progress (self-reported, not verified)", "-" * 52,
           f"Points fully checked: {points_done} of {total_points}",
           f"Selling readiness tasks done: {seller_done} of {len(SELLER_READINESS)}", "",
           "Estimates are indicative and based on records available to the application. They are not guaranteed offers "
           "or verified market prices."]
st.download_button(
    "⬇️ Download this car's report", data="\n".join(report),
    file_name="AI_AutoInsight_Car_Care_Report.txt", mime="text/plain",
    use_container_width=True, key=f"care_download_{selected}",
)

# ============================================================
# NEXT STEPS  (every button opens an existing page)
# ============================================================
sec("What would you like to do next?", anchor="aai-next")
render("""
    <div class="aai-next-wrap"><h3>Keep going with this car</h3>
    <p>Check whether the price is fair, compare it with another car, or ask our advisor.</p></div>
""")

with st.container(key="aai_actions"):
    b1, b2, b3, b4, b5 = st.columns(5, gap="small")

    with b1:
        if st.button("Check Fair Price", type="primary", use_container_width=True, key="care_go_price"):
            ss["selected_car_record"] = int(selected)  # Price Intelligence reads this record
            go_to_page("price")

    with b2:
        if st.button("Compare This Car", use_container_width=True, key="care_go_compare"):
            picks = []
            for item in ss.get("cmp_pick", []):
                try:
                    picks.append(int(item))
                except (TypeError, ValueError):
                    continue
            if int(selected) in picks:
                ss["cmp_pick"] = picks
                go_to_page("compare")
            elif len(picks) >= MAX_COMPARE_CARS:
                st.warning(f"Your comparison already has {MAX_COMPARE_CARS} cars. Remove one in Compare Cars first.")
            else:
                ss["cmp_pick"] = picks + [int(selected)]
                go_to_page("compare")

    with b3:
        if st.button(
            "Find Nearby Service Centres",
            use_container_width=True,
            key="care_go_map",
            help="Find nearby car service and repair centres."
        ):
            ss["map_context"] = {
                "purpose": "care",
                "sub": "mechanic",
                "city": vehicle["city"],
                "selected_car_record": int(selected),
                "selected_car_name": vehicle["name"],
                "source_page": "maintenance",
            }
            st.switch_page("pages/map_view.py")
    with b4:
        if st.button("Get AI Car Advice", use_container_width=True, key="care_go_advisor"):
            record = {
                "car_name": vehicle["name"], "yr_mfr": vehicle["year"], "fuel_type": vehicle["fuel"],
                "city": vehicle["city"], "transmission": vehicle["trans"],
                "kms_run": vehicle["km"], "sale_price": vehicle["price"],
            }
            for shared_key in ("ai_autoinsight_selected_car", "selected_car_for_prediction", "selected_car_for_maintenance"):
                ss[shared_key] = record  # the same keys the Recommendations page sets
            go_to_page("advisor")

    with b5:
        if st.button("Browse Used Cars", use_container_width=True, key="care_go_browse"):
            go_to_page("browse")


footer()