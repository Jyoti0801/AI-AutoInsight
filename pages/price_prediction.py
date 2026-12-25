from pathlib import Path
import base64
import html
import io
import mimetypes
import os
import re

import joblib
import numpy as np
import pandas as pd
import streamlit as st
from database.nebula import footer

from database.nebula import render_nav, footer

# Optional helpers used by the home page. If a helper is missing the page
# falls back to the original navigation, so nothing breaks.
try:
    from database.nebula import top_nav
except ImportError:  # pragma: no cover
    top_nav = None
try:
    from database.nebula import enhance_frontend
except ImportError:  # pragma: no cover
    enhance_frontend = None

try:
    import plotly.graph_objects as go
except ImportError:  # pragma: no cover
    go = None

# Optional: only needed for the same online car photos Browse Cars uses.
try:
    import requests
except ImportError:  # pragma: no cover
    requests = None
try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

# =========================================================
# PAGE CONFIGURATION
# =========================================================
st.set_page_config(
    page_title="Price Intelligence | AI-AutoInsight",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PROJECT_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = PROJECT_DIR / "models"
DATA_DIR = PROJECT_DIR / "data" / "cleaned"

MODEL_PATH = MODEL_DIR / "gradient_boosting_price_model.pkl"
FEATURES_PATH = MODEL_DIR / "price_model_features.pkl"

ORIGINAL_DATA_PATH = DATA_DIR / "used_cars_cleaned.csv"
# The page has always used used_cars_feature_engineered.csv. If that file is
# missing, the "_final" version is used instead.
ENGINEERED_DATA_CANDIDATES = [
    DATA_DIR / "used_cars_feature_engineered.csv",
    DATA_DIR / "used_cars_feature_engineered_final.csv",
]

# Car photos: the same folder Browse Cars (discover_cars.py) and nebula.py use.
# Files are named after the car, e.g. images/cars/hyundai_i20.jpg
IMAGE_DIRS = [PROJECT_DIR / "images" / "cars"]
if (Path.cwd() / "images" / "cars") not in IMAGE_DIRS:
    IMAGE_DIRS.append(Path.cwd() / "images" / "cars")
IMAGE_EXTENSIONS = (".webp", ".jpg", ".jpeg", ".png")
DEFAULT_IMAGE_NAME = "default_car"   # generic image, never treated as a match

if load_dotenv is not None:
    try:
        load_dotenv(PROJECT_DIR / ".env")
    except Exception:
        pass
UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()

# Optional width override. None = use the shared width from database/nebula.py,
# exactly like the other pages. (Browse Cars sets 1500 itself.)
PAGE_MAX_WIDTH_PX = None

# Measured on the held-out test set (from the project report).
MODEL_MAE = 51438.83

MAX_RESULTS = 40
RECENT_SHOWN = 4
HISTORY_LIMIT = 50
PLACEHOLDER_TEXT = {"", "nan", "none", "null", "unknown", "n/a", "na", "-", "nil"}

# =========================================================
# THEME  (cream + deep-green, matching the reference design)
# =========================================================
if enhance_frontend is not None:
    try:
        enhance_frontend()
    except Exception:
        pass

PAGE_CSS = """
    <style>
    :root {
        --pi-ink: #121815;
        --pi-green-d: #064E43;
        --pi-green: #087A65;
        --pi-green-l: #1c8a63;
        --pi-mint: #D7EBE0;
        --pi-cream: #F6F4EB;
        --pi-card: #FFFFFF;
        --pi-line: #E6EAE3;
        --pi-muted: #5d6f68;
    }
    .stApp {
        background:
            radial-gradient(ellipse at 92% 18%, rgba(160, 205, 185, .55), transparent 34%),
            radial-gradient(ellipse at 0% 0%, rgba(255, 255, 255, .9), transparent 40%),
            var(--pi-cream);
        color: var(--pi-ink);
    }
    h1, h2, h3, h4 { color: var(--pi-ink) !important; letter-spacing: -.4px; }
    p, label, li, span { color: var(--pi-ink); }
    hr { border-color: var(--pi-line); }
    /* Reduce excessive space below the top navigation */
    [data-testid="stMainBlockContainer"] {
        padding-top: 0.5rem !important;
    }

    [data-testid="stMainBlockContainer"] > div:first-child {
        padding-top: 0 !important;
    }

    @keyframes pi-rise {
        from { opacity: 0; transform: translateY(6px); }
        to   { opacity: 1; transform: none; }
    }
    @media (prefers-reduced-motion: reduce) {
        .pi-car, .pi-title { animation: none !important; }
    }

    /* ---------- page title ---------- */
    .pi-title {
        font-size: clamp(34px, 5vw, 56px); font-weight: 800; color: var(--pi-ink);
        letter-spacing: -1.5px; line-height: 1.1; margin: 26px 0 22px;
        animation: pi-rise .4s ease both;
    }

    /* ---------- big cards (keyed containers) ---------- */
    .st-key-pi-left, .st-key-pi-right {
        background: rgba(255, 255, 255, .78);
        border: 1px solid rgba(255, 255, 255, .9);
        border-radius: 28px; padding: 18px;
        box-shadow: 0 14px 40px rgba(24, 51, 46, .09);
    }
    .st-key-pi-right { padding: 26px 30px 24px; }

    /* left card */
    .pi-photo {
        position: relative; height: 270px; border-radius: 20px; overflow: hidden;
        background: linear-gradient(160deg, #e4efe8, #f4f6ef 70%);
        display: flex; align-items: center; justify-content: center;
    }
    .pi-photo img {
        position: absolute; inset: 0; width: 100%; height: 100%;
        object-fit: cover; display: block;
    }
    .pi-photo svg { width: 78%; height: auto; }
    .pi-credit { font-size: 10px; color: var(--pi-muted); margin: 8px 6px 0; }
    .pi-credit a { color: var(--pi-muted); }
    .pi-car-title { font-size: 34px; font-weight: 800; letter-spacing: -.8px;
        line-height: 1.15; margin: 20px 6px 4px; color: var(--pi-ink); }
    .pi-car-sub { font-size: 21px; font-weight: 600; margin: 4px 6px 0; color: #1d2a25; }
    .pi-car-extra { font-size: 14px; color: var(--pi-muted); margin: 8px 6px 4px; }

    /* right card */
    .pi-price-label {
        display: inline-block; font-size: 24px; font-weight: 700;
        color: #1d2a25; padding: 2px 14px 2px 0;
    }
    .pi-price-amount {
        font-size: clamp(44px, 6vw, 76px); font-weight: 850; color: #0d0f0e;
        letter-spacing: -2px; line-height: 1.05; margin: 2px 0 14px;
        overflow-wrap: anywhere;
    }
    .pi-pill {
        display: inline-block; padding: 12px 26px; border-radius: 16px;
        background: var(--pi-mint); color: #1f4d43; font-size: 21px; font-weight: 700;
    }
    .pi-prompt { font-size: 17px; color: var(--pi-muted); line-height: 1.7; margin: 10px 0 18px; }
    .pi-section { font-size: 28px; font-weight: 800; letter-spacing: -.5px;
        margin: 26px 0 14px; color: var(--pi-ink); }
    .pi-insight { display: flex; gap: 14px; align-items: flex-start;
        font-size: 18px; line-height: 1.4; margin-bottom: 14px; color: #1d2a25; }
    .pi-tick {
        flex: 0 0 34px; width: 34px; height: 34px; border-radius: 50%;
        background: #2f9e6b; display: flex; align-items: center; justify-content: center;
        box-shadow: 0 3px 8px rgba(47, 158, 107, .35);
    }
    .pi-note { font-size: 12.5px; color: var(--pi-muted); line-height: 1.65; margin-top: 10px; }
    .pi-chart-cap { font-size: 12px; color: var(--pi-muted); text-align: center; margin-top: -4px; }

    /* ---------- inputs ---------- */
    [data-testid="stTextInput"] div[data-baseweb="input"],
    [data-testid="stTextInput"] div[data-baseweb="base-input"] {
        background: #F7F8F3; border-radius: 12px;
    }
    [data-testid="stTextInput"] div[data-baseweb="input"] {
        border: 1px solid var(--pi-line); min-height: 50px;
    }
    [data-testid="stTextInput"] div[data-baseweb="input"]:focus-within {
        border-color: var(--pi-green); box-shadow: none;
    }
    [data-testid="stTextInput"] input { font-size: 15px; color: var(--pi-ink); }
    [data-baseweb="select"] > div {
        background: #F7F8F3; border-radius: 10px; border-color: var(--pi-line);
    }
    [data-testid="stExpander"] {
        border: 1px solid var(--pi-line); border-radius: 18px;
        background: rgba(255, 255, 255, .72);
    }
    .pi-chip {
        display: inline-block; padding: 4px 12px; margin: 0 6px 6px 0;
        border-radius: 999px; font-size: 13px; color: #1f4d43;
        border: 1px solid #b9d9c9; background: var(--pi-mint);
    }

    /* ---------- result list cards ---------- */
    .pi-car {
        padding: 14px 16px; margin: 0 0 6px; border-radius: 16px;
        border: 1px solid var(--pi-line); background: #FFFFFF;
        animation: pi-rise .3s ease both;
    }
    .pi-car--selected { border-color: var(--pi-green); box-shadow: 0 0 0 1px var(--pi-green); }
    .pi-car-top { display: flex; justify-content: space-between; gap: 12px; }
    .pi-car-name { font-size: 16px; font-weight: 750; color: var(--pi-ink); line-height: 1.3; }
    .pi-car-variant { font-size: 13px; color: var(--pi-muted); margin-top: 2px; }
    .pi-car-price { text-align: right; white-space: nowrap; font-weight: 750; color: var(--pi-ink); }
    .pi-car-price small { display: block; font-size: 10px; font-weight: 600;
        color: var(--pi-muted); text-transform: uppercase; letter-spacing: 1px; }
    .pi-car-meta { font-size: 13px; color: var(--pi-muted); margin-top: 6px; }
    .pi-empty {
        padding: 30px 22px; text-align: center; border-radius: 20px;
        border: 1px dashed #b9d9c9; color: var(--pi-muted); background: rgba(255,255,255,.6);
    }
    .pi-empty b { color: var(--pi-ink); display: block; font-size: 18px; margin-bottom: 6px; }

    /* ---------- price factors (SHAP) ---------- */
    .pi-factor {
        display: flex; justify-content: space-between; align-items: center; gap: 10px;
        padding: 10px 12px; margin-bottom: 8px; border-radius: 12px;
        background: #FFFFFF; border: 1px solid var(--pi-line);
    }
    .pi-factor b { color: var(--pi-ink); display: block; font-size: 14px; }
    .pi-factor span { color: var(--pi-muted); font-size: 12.5px; }
    .pi-factor .pi-amt { font-weight: 800; white-space: nowrap; font-size: 14px; }
    .pi-up .pi-amt { color: #1c8a63; }
    .pi-down .pi-amt { color: #c0564d; }

    /* ---------- buttons ----------
       Scoped so they never touch the shared navbar buttons (their keys all
       start with "nd_"). */
    __BTN__ {
        border-radius: 12px; min-height: 44px; font-weight: 700; transition: .2s ease;
        background: #FFFFFF; color: var(--pi-green-d); border: 1px solid #b9d9c9;
    }
    __BTN__:hover { border-color: var(--pi-green); color: var(--pi-green); }
    __BTN__[kind="primary"],
    __BTN__[data-testid="stBaseButton-primary"] {
        background: var(--pi-green-d); color: #fff; border: none; min-height: 52px; font-size: 16px;
    }
    __BTN__[kind="primary"]:hover,
    __BTN__[data-testid="stBaseButton-primary"]:hover { background: var(--pi-green); color: #fff; }
    __BTN__:disabled { opacity: .55; }

    /* "View Similar Cars" mint pill with leaf mark */
    div.st-key-pi_similar.st-key-pi_similar button {
        background: var(--pi-mint); border: none; color: #123f36;
        min-height: 62px; font-size: 20px; font-weight: 700; border-radius: 20px;
        justify-content: flex-start; padding-left: 22px;
    }
    div.st-key-pi_similar.st-key-pi_similar button:hover { background: #c8e3d6; color: #123f36; }
    .st-key-pi_similar button::before {
        content: ""; display: inline-block; width: 24px; height: 24px; margin-right: 14px;
        background: #0b8a62; border-radius: 55% 0 55% 0; transform: rotate(8deg);
    }

    @media (max-width: 760px) {
        .st-key-pi-right { padding: 18px; }
        .pi-car-top { flex-direction: column; gap: 6px; }
        .pi-car-price { text-align: left; }
        .pi-photo { height: 200px; }
    }
    
/* Price Intelligence - Explore More Buttons */
div[class*="st-key-pi_go_maintenance"] button,
div[class*="st-key-pi_go_advisor"] button,
div[class*="st-key-pi_go_browse"] button,
div[class*="st-key-pi_go_map"] button {
    background: #064E43 !important;
    color: #FFFFFF !important;
    border: 1px solid #064E43 !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    transition: all 0.2s ease-in-out !important;
}

div[class*="st-key-pi_go_maintenance"] button *,
div[class*="st-key-pi_go_advisor"] button *,
div[class*="st-key-pi_go_browse"] button *,
div[class*="st-key-pi_go_map"] button * {
    color: #FFFFFF !important;
}

div[class*="st-key-pi_go_maintenance"] button:hover,
div[class*="st-key-pi_go_advisor"] button:hover,
div[class*="st-key-pi_go_browse"] button:hover,
div[class*="st-key-pi_go_map"] button:hover {
    background: #083D35 !important;
    border-color: #D9BC82 !important;
    color: #FFFFFF !important;
}
    </style>
    """

_BTN = 'div:not([class*="st-key-nd_"]) > .stButton > button'
_css = PAGE_CSS.replace("__BTN__", _BTN)
if PAGE_MAX_WIDTH_PX:
    _css = _css.replace(
        "</style>",
        f".block-container {{ max-width: {int(PAGE_MAX_WIDTH_PX)}px; }}</style>",
    )
st.markdown(_css, unsafe_allow_html=True)

# =========================================================
# AUTHENTICATION  (unchanged behaviour)
# =========================================================
if not st.session_state.get("logged_in", False):
    st.warning("Please log in to access Price Intelligence.")
    st.switch_page("pages/login.py")
    st.stop()

user = st.session_state.get("user", {})
if not isinstance(user, dict):
    user = {}


def draw_navigation():
    """Top navigation bar like the reference; original nav as a fallback."""
    if top_nav is not None:
        try:
            top_nav(active="Price Intelligence")
            return
        except Exception:
            pass
    render_nav(dark_sidebar=True)


draw_navigation()


# =========================================================
# SMALL HELPERS
# =========================================================
def esc(value):
    """Escape text before it goes into custom HTML."""
    return html.escape(str(value))


def render_html(markup):
    """Render HTML safely (collapsed so Markdown never treats it as code)."""
    flat = " ".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(flat, unsafe_allow_html=True)


def to_float(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if np.isfinite(number) else None


def indian_number(value):
    """12345678 -> 1,23,45,678 (Indian digit grouping)."""
    number = to_float(value)
    if number is None:
        return "—"
    n = int(round(number))
    sign = "-" if n < 0 else ""
    digits = str(abs(n))
    if len(digits) <= 3:
        return sign + digits
    head, tail = digits[:-3], digits[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return sign + ",".join(parts + [tail])


def format_price(value):
    """₹5.25 lakh / ₹1.20 crore / ₹85,000."""
    number = to_float(value)
    if number is None:
        return "Not available"
    sign = "-" if number < 0 else ""
    amount = abs(number)
    if amount >= 1e7 or round(amount / 1e5, 2) >= 100:
        return f"{sign}₹{amount / 1e7:.2f} crore"
    if amount >= 1e5:
        return f"{sign}₹{amount / 1e5:.2f} lakh"
    return f"{sign}₹{indian_number(amount)}"


def pretty(text):
    """Tidy inconsistent capitalisation (PETROL / petrol -> Petrol)."""
    if not text:
        return ""
    if (text.isupper() and len(text) > 4) or text.islower():
        return text.title()
    words = []
    for word in text.split(" "):
        if word.isalpha() and (word.islower() or (word.isupper() and len(word) > 4)):
            word = word.capitalize()
        words.append(word)
    return " ".join(words)


def clean_text_series(series):
    """Strip, collapse spaces and blank-out placeholder values."""
    cleaned = series.astype(object).where(series.notna(), "")
    cleaned = (
        cleaned.astype(str)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )
    return cleaned.where(~cleaned.str.lower().isin(PLACEHOLDER_TEXT), "")


def normalise_series(series):
    return (
        series.str.lower()
        .str.replace(r"[^a-z0-9]+", " ", regex=True)
        .str.replace(r"\s+", " ", regex=True)
        .str.strip()
    )


def normalise_query(query):
    query = re.sub(r"[^a-z0-9]+", " ", str(query).lower())
    return re.sub(r"\s+", " ", query).strip()


def join_bits(*bits):
    return " · ".join(str(bit) for bit in bits if bit)


def owners_text(value):
    number = to_float(value)
    if number is None or number < 0:
        return ""
    count = int(number)
    return f"{count} owner" if count == 1 else f"{count} owners"


def valid_record(value, size):
    """Return a safe integer row position, or None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if 0 <= number < size else None


# =========================================================
# LOAD EXISTING MODEL, FEATURE LIST AND DATASETS
# =========================================================
@st.cache_resource
def load_model_and_features():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Trained model not found: {MODEL_PATH}")
    if not FEATURES_PATH.exists():
        raise FileNotFoundError(f"Model feature list not found: {FEATURES_PATH}")

    model = joblib.load(MODEL_PATH)
    features = list(joblib.load(FEATURES_PATH))

    if not hasattr(model, "predict"):
        raise TypeError("The saved model does not support prediction.")
    if not features:
        raise ValueError("The saved model feature list is empty.")

    expected = getattr(model, "feature_names_in_", None)
    if expected is not None and list(expected) != features:
        raise ValueError(
            "The saved feature list does not match the order the model "
            "was trained with."
        )
    return model, features


@st.cache_resource
def load_shap_function():
    # Optional: only needed for "What affects this car's price?".
    from shap_explainer import explain_car_price
    return explain_car_price


def build_catalog(original):
    """Clean, display-ready copy of the original data (same row order)."""
    index = original.index

    def text(column):
        if column in original.columns:
            return clean_text_series(original[column])
        return pd.Series("", index=index, dtype=object)

    def number(column):
        if column in original.columns:
            values = pd.to_numeric(original[column], errors="coerce")
            return values.replace([np.inf, -np.inf], np.nan)
        return pd.Series(np.nan, index=index, dtype=float)

    name = text("car_name").map(pretty)
    variant = text("variant").map(pretty)
    model_name = text("model").map(pretty)
    make = text("make").map(pretty)
    first_word = name.str.split().str[0].fillna("")
    brand = make.where(make != "", first_word)

    fuel = text("fuel_type").map(pretty)
    trans = text("transmission").map(pretty)
    body = text("body_type").map(pretty)
    city = text("city").map(pretty)

    year = number("yr_mfr")
    year = year.where(year.between(1980, 2100))
    kms = number("kms_run")
    kms = kms.where(kms >= 0)
    owners = number("total_owners")
    owners = owners.where(owners >= 0)
    price = number("sale_price")
    price = price.where(price > 0)

    haystack = normalise_series(
        brand + " " + model_name + " " + name + " " + variant
    )

    catalog = pd.DataFrame(
        {
            "name": name, "variant": variant, "brand": brand,
            "fuel": fuel, "trans": trans, "body": body, "city": city,
            "year": year, "kms": kms, "owners": owners, "price": price,
            "hay": haystack,
            "hay_compact": haystack.str.replace(" ", "", regex=False),
        },
        index=index,
    )
    for column in ["brand", "fuel", "trans", "body", "city"]:
        catalog[f"{column}_key"] = catalog[column].str.lower()
    catalog["name_key"] = catalog["name"].str.lower()

    options = {}
    for column in ["brand", "fuel", "trans", "body", "city"]:
        pairs = catalog.loc[catalog[column] != "", [f"{column}_key", column]]
        if pairs.empty:
            options[column] = []
            continue
        best = pairs.groupby(f"{column}_key")[column].agg(
            lambda s: s.value_counts().idxmax()
        )
        options[column] = sorted(best.tolist(), key=str.lower)
    return catalog, options


@st.cache_data(show_spinner=False)
def load_car_data():
    engineered_path = next((p for p in ENGINEERED_DATA_CANDIDATES if p.exists()), None)
    if engineered_path is None:
        raise FileNotFoundError(
            "Engineered dataset not found: "
            + " or ".join(str(p) for p in ENGINEERED_DATA_CANDIDATES)
        )
    if not ORIGINAL_DATA_PATH.exists():
        raise FileNotFoundError(f"Original cleaned dataset not found: {ORIGINAL_DATA_PATH}")

    engineered = pd.read_csv(engineered_path)
    original = pd.read_csv(ORIGINAL_DATA_PATH)
    engineered.columns = engineered.columns.astype(str).str.strip()
    original.columns = original.columns.astype(str).str.strip()

    for frame, label in ((engineered, "engineered"), (original, "original")):
        if "sale_price" not in frame.columns:
            raise ValueError(f"'sale_price' is missing from the {label} dataset.")
    if "car_name" not in original.columns:
        raise ValueError("'car_name' is missing from the original dataset.")

    # Rows are paired by position, so both files must line up exactly.
    if len(engineered) != len(original):
        raise ValueError(
            "The two datasets have different row counts, so their rows "
            "cannot safely be matched."
        )

    engineered = engineered.reset_index(drop=True)
    original = original.reset_index(drop=True)

    engineered_prices = pd.to_numeric(engineered["sale_price"], errors="coerce")
    original_prices = pd.to_numeric(original["sale_price"], errors="coerce")
    if not np.allclose(
        engineered_prices.to_numpy(dtype=float),
        original_prices.to_numpy(dtype=float),
        equal_nan=True,
    ):
        raise ValueError(
            "Sale prices do not match row by row between the two datasets. "
            "Both files must come from the same records."
        )

    catalog, options = build_catalog(original)
    return engineered, original, catalog, options


try:
    price_model, price_features = load_model_and_features()
    engineered_cars, original_cars, catalog, option_lists = load_car_data()

    missing_features = [f for f in price_features if f not in engineered_cars.columns]
    if missing_features:
        raise ValueError(
            "Some model inputs are missing from the engineered dataset: "
            + ", ".join(missing_features[:12])
        )
except Exception as exc:
    st.error("Price Intelligence is temporarily unavailable.")
    st.info(
        "Please check that the model files and cleaned datasets are in "
        "their usual folders."
    )
    with st.expander("Details for the developer"):
        st.code(str(exc))
    footer()
    st.stop()

TOTAL_CARS = len(original_cars)


# =========================================================
# MODEL INPUT  (exact saved feature order, nothing altered)
# =========================================================
def prepare_car_features(row, features):
    missing = [f for f in features if f not in row.columns]
    if missing:
        raise ValueError("Missing model features: " + ", ".join(missing[:12]))

    model_input = row[features].copy()
    for column in features:
        model_input[column] = pd.to_numeric(model_input[column], errors="coerce")

    if model_input.isna().any().any():
        bad = model_input.columns[model_input.isna().any()].tolist()
        raise ValueError(
            "This record has missing or non-numeric model inputs: "
            + ", ".join(bad[:12])
        )
    if not np.isfinite(model_input.to_numpy(dtype=float)).all():
        raise ValueError("Model inputs contain infinite or invalid values.")
    return model_input


# =========================================================
# SESSION HISTORY  (same keys/schema as before)
# =========================================================
def get_history():
    history = st.session_state.get("prediction_history", [])
    if not isinstance(history, list):
        return []
    clean = []
    for item in history:
        if not isinstance(item, dict):
            continue
        record = valid_record(item.get("record_index"), TOTAL_CARS)
        if record is None or to_float(item.get("prediction")) is None:
            continue
        clean.append(item)
    return clean


def get_saved_result(record):
    for item in reversed(get_history()):
        if int(item["record_index"]) == record:
            return item
    return None


def save_result(result):
    history = [h for h in get_history() if int(h["record_index"]) != result["record_index"]]
    history.append(result.copy())
    st.session_state["prediction_history"] = history[-HISTORY_LIMIT:]
    st.session_state["price_prediction_result"] = result


def select_car(record):
    st.session_state["selected_car_record"] = int(record)
    st.session_state.pop("pi_error", None)


def clear_history():
    st.session_state["prediction_history"] = []


def clear_filters(defaults):
    for key, value in defaults.items():
        st.session_state[key] = value


# =========================================================
# ESTIMATE  (the real trained model; runs as a button callback)
# =========================================================
def run_estimate(record):
    try:
        car = catalog.loc[record]
        model_input = prepare_car_features(engineered_cars.loc[[record]], price_features)
        prediction = float(np.asarray(price_model.predict(model_input)).reshape(-1)[0])
        if not np.isfinite(prediction) or prediction <= 0:
            raise ValueError("The model did not return a usable price.")
        save_result(
            {
                "record_index": int(record),
                "car_name": car["name"] or "Unknown car",
                "prediction": prediction,
                "actual_price": to_float(car["price"]),
                "timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        )
        st.session_state.setdefault("pi_factors", {}).pop(record, None)
        st.session_state.pop("pi_error", None)
    except Exception as exc:
        st.session_state["pi_error"] = str(exc)


# =========================================================
# SEARCH & FILTER LOGIC
# =========================================================
def search_mask(frame, query):
    mask = pd.Series(True, index=frame.index)
    q = normalise_query(query)
    if not q:
        return mask
    for token in q.split():
        mask &= frame["hay"].str.contains(token, regex=False)
    return mask | frame["hay_compact"].str.contains(q.replace(" ", ""), regex=False)


def apply_filters(frame, query, picks, budget_lo, budget_hi):
    mask = search_mask(frame, query)
    for column, picked in picks.items():
        if picked:
            mask &= frame[f"{column}_key"] == picked.lower()
    if budget_lo is not None:
        mask &= frame["price"] >= budget_lo * 1e5
    if budget_hi is not None:
        mask &= frame["price"] <= budget_hi * 1e5
    return frame[mask]


# =========================================================
# PRICE FACTORS  (translated SHAP output — unchanged logic)
# =========================================================
FEATURE_GROUPS = {
    "yr_mfr": "age", "car_age": "age",
    "kms_run": "kms", "kms_per_year": "kms",
    "total_owners": "owners",
    "car_name_freq": "model", "variant_freq": "model", "model_freq": "model",
    "registered_city_freq": "location", "rto_freq": "location",
    "times_viewed": "interest",
    "ad_year": "listing", "ad_month": "listing",
}
PREFIX_GROUPS = [
    ("fuel", "fuel"), ("transmission", "transmission"), ("body", "body"),
    ("registered_city", "location"), ("city", "location"), ("rto", "location"),
    ("make", "model"), ("brand", "model"), ("model", "model"),
    ("variant", "model"), ("car_name", "model"), ("owner", "owners"),
    ("km", "kms"),
]
GROUP_LABELS = {
    "age": "Age of the car",
    "kms": "Kilometres driven",
    "owners": "Number of owners",
    "model": "Model and variant",
    "location": "Registration location",
    "interest": "Popularity of the listing",
    "listing": "When the car was listed",
    "fuel": "Fuel type",
    "transmission": "Transmission",
    "body": "Body type",
}


def feature_group(feature):
    name = str(feature)
    if name in FEATURE_GROUPS:
        return FEATURE_GROUPS[name]
    lowered = name.lower()
    for prefix, group in PREFIX_GROUPS:
        if lowered.startswith(prefix):
            return group
    return f"other:{name}"


def group_label(group):
    if group.startswith("other:"):
        return group[6:].replace("_", " ").strip().capitalize()
    return GROUP_LABELS.get(group, group)


def group_detail(group, row):
    """This car's own value for a factor, in plain words."""
    def has(value):
        return value is not None and not (isinstance(value, float) and np.isnan(value))
    if group == "age" and has(row["year"]):
        return f"{int(row['year'])} model"
    if group == "kms" and has(row["kms"]):
        return f"{indian_number(row['kms'])} km"
    if group == "owners":
        return owners_text(row["owners"])
    if group == "model":
        return row["name"]
    if group == "location":
        return row["city"]
    if group == "fuel":
        return row["fuel"]
    if group == "transmission":
        return row["trans"]
    if group == "body":
        return row["body"]
    return ""


def compute_factors(record, prediction):
    """Real SHAP values from the existing explainer, grouped in plain words."""
    try:
        model_input = prepare_car_features(engineered_cars.loc[[record]], price_features)
        result = load_shap_function()(model_input)

        explanation = result["explanation"]
        values = np.asarray(explanation.values, dtype=float)
        if values.ndim == 2:
            values = values[0]
        values = values.reshape(-1)
        if len(values) != len(price_features):
            raise ValueError("Explanation does not match the model inputs.")

        baseline = result.get("baseline") if hasattr(result, "get") else None
        if baseline is None:
            baseline = getattr(explanation, "base_values", None)
        baseline = float(np.asarray(baseline, dtype=float).reshape(-1)[0])

        tolerance = max(0.02 * abs(prediction), 5000)
        if abs(baseline + values.sum() - prediction) > tolerance:
            return {"ok": False}

        totals = {}
        for feature, value in zip(price_features, values):
            group = feature_group(feature)
            totals[group] = totals.get(group, 0.0) + float(value)

        row = catalog.loc[record]
        floor = max(0.005 * abs(prediction), 2000)
        items = [
            (group_label(g), group_detail(g, row), v)
            for g, v in totals.items() if abs(v) >= floor
        ]
        up = sorted((i for i in items if i[2] > 0), key=lambda i: -i[2])[:3]
        down = sorted((i for i in items if i[2] < 0), key=lambda i: i[2])[:3]
        return {"ok": True, "up": up, "down": down}
    except Exception:
        return {"ok": False}


def factor_html(label, detail, amount, up):
    sign = "+" if up else "−"
    css_class = "pi-up" if up else "pi-down"
    detail_html = "<span>" + esc(detail) + "</span>" if detail else ""
    return (
        f'<div class="pi-factor {css_class}">'
        f'<div><b>{esc(label)}</b>{detail_html}</div>'
        f'<div class="pi-amt">{sign}{esc(format_price(abs(amount)))}</div></div>'
    )


def render_factors(factors):
    if factors.get("ok") and (factors["up"] or factors["down"]):
        st.write(
            "Compared with a typical car in our data, these details moved "
            "this car's estimate the most."
        )
        left, right = st.columns(2)
        with left:
            st.markdown("**Helping the price**")
            if factors["up"]:
                render_html("".join(factor_html(l, d, a, True) for l, d, a in factors["up"]))
            else:
                st.caption("Nothing stands out.")
        with right:
            st.markdown("**Holding the price back**")
            if factors["down"]:
                render_html("".join(factor_html(l, d, a, False) for l, d, a in factors["down"]))
            else:
                st.caption("Nothing stands out.")
        st.caption(
            "Other details have smaller effects. This describes how the "
            "estimate was formed; it does not guarantee a selling price."
        )
    else:
        st.info("A car-specific breakdown isn't available for this estimate right now.")
        st.markdown(
            "**General guide for used cars** (not specific to this car):\n"
            "- Newer cars usually keep more of their value.\n"
            "- Higher kilometres driven usually lower the price.\n"
            "- Fewer previous owners is generally preferred by buyers.\n"
            "- Fuel type, transmission and how popular a model is can all "
            "affect the price."
        )


# =========================================================
# MARKET CONTEXT  (real figures from your own dataset)
# =========================================================
def comparables(record):
    """Median recorded price of similar cars: same model first, then brand+fuel."""
    row = catalog.loc[record]
    year = to_float(row["year"])
    if year is None:
        return None
    base = catalog[
        catalog["price"].notna()
        & (catalog.index != record)
        & catalog["year"].between(year - 1, year + 1)
    ]
    tiers = []
    if row["name"]:
        tiers.append((base[base["name_key"] == row["name_key"]], f"similar {row['name']} cars"))
    if row["brand"]:
        sub = base[base["brand_key"] == row["brand_key"]]
        if row["fuel"]:
            sub = sub[sub["fuel_key"] == row["fuel_key"]]
        tiers.append((sub, f"similar {row['brand']} cars"))
    for sub, label in tiers:
        if len(sub) >= 5:
            return float(sub["price"].median()), int(len(sub)), label
    return None


def trend_data(record):
    """Median recorded price by model year for the same model (or brand+fuel)."""
    row = catalog.loc[record]
    frame = catalog[catalog["price"].notna() & catalog["year"].notna()]
    tiers = []
    if row["name"]:
        tiers.append((frame[frame["name_key"] == row["name_key"]], row["name"]))
    if row["brand"]:
        sub = frame[frame["brand_key"] == row["brand_key"]]
        if row["fuel"]:
            sub = sub[sub["fuel_key"] == row["fuel_key"]]
        tiers.append((sub, f"{row['brand']} {row['fuel']}".strip() + " cars"))
    for sub, label in tiers:
        grouped = sub.groupby("year")["price"].agg(["median", "count"])
        grouped = grouped[grouped["count"] >= 2]
        if len(grouped) >= 3:
            return grouped["median"], label
    return None


def build_insights(record, estimate, recorded):
    items = []
    comp = comparables(record)
    if comp is not None:
        median, count, label = comp
        diff = (estimate - median) / median * 100
        if abs(diff) <= 2:
            items.append(f"In line with the median recorded price of {count} {label}")
        else:
            direction = "lower" if diff < 0 else "higher"
            items.append(
                f"This estimate is {abs(diff):.0f}% {direction} than the median "
                f"recorded price of {count} {label}"
            )
    if recorded is not None and recorded > 0:
        change = (estimate - recorded) / recorded * 100
        if abs(change) <= 5:
            items.append("Very close to the price recorded for this car in our data")
        else:
            direction = "higher" if change > 0 else "lower"
            items.append(
                f"{abs(change):.0f}% {direction} than the price recorded for this car"
            )
    if not items:
        items.append("Estimated by your trained price model")
    return items


def trend_figure(record, estimate):
    if go is None:
        return None, ""
    data = trend_data(record)
    if data is None:
        return None, ""
    series, label = data
    years = [int(y) for y in series.index]
    values = [float(v) / 1e5 for v in series.values]

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=years, y=values, mode="lines+markers", name="Median recorded price",
            line=dict(color="#1c8a63", width=3),
            marker=dict(size=9, color="#1c8a63", line=dict(color="#ffffff", width=2)),
            hovertemplate="%{x}: ₹%{y:.2f} lakh<extra></extra>",
        )
    )
    year = to_float(catalog.loc[record, "year"])
    if year is not None and years[0] - 1 <= year <= years[-1] + 1:
        fig.add_trace(
            go.Scatter(
                x=[int(year)], y=[estimate / 1e5], mode="markers", name="This estimate",
                marker=dict(size=14, color="#E0A526", symbol="diamond",
                            line=dict(color="#ffffff", width=2)),
                hovertemplate="This estimate: ₹%{y:.2f} lakh<extra></extra>",
            )
        )
    fig.update_layout(
        height=250, margin=dict(l=4, r=4, t=6, b=4), showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,.55)",
        xaxis=dict(dtick=1, tickformat="d", showgrid=True, gridcolor="rgba(0,0,0,.05)",
                   tickfont=dict(size=10, color="#6b7c75"), zeroline=False),
        yaxis=dict(showgrid=True, gridcolor="rgba(0,0,0,.05)", ticksuffix="L",
                   tickfont=dict(size=10, color="#6b7c75"), zeroline=False),
    )
    return fig, label


# =========================================================
# CAR VISUAL  (local images/cars file -> dataset URL -> Unsplash -> fallback)
# =========================================================
PLACEHOLDER_SVG = (
    '<svg viewBox="0 0 400 170" xmlns="http://www.w3.org/2000/svg">'
    '<ellipse cx="200" cy="150" rx="150" ry="9" fill="#0b3b33" opacity=".12"/>'
    '<path d="M48 120c0-18 10-30 30-34l42-30c8-6 18-9 28-9h62c12 0 22 4 31 12l32 27'
    'c22 3 38 8 38 24v10c0 6-4 10-10 10h-18a30 30 0 0 0-60 0H140a30 30 0 0 0-60 0H58'
    'c-6 0-10-4-10-10z" fill="#1c8a63"/>'
    '<path d="M138 62h56v28h-84zM204 62h30c6 0 11 2 15 6l20 22h-65z" fill="#d7ebe0"/>'
    '<circle cx="110" cy="132" r="22" fill="#12261f"/><circle cx="110" cy="132" r="10" fill="#cfd8d3"/>'
    '<circle cx="290" cy="132" r="22" fill="#12261f"/><circle cx="290" cy="132" r="10" fill="#cfd8d3"/>'
    "</svg>"
)


def _norm_key(text):
    """Same normalisation Browse Cars uses: 'Hyundai i20' -> 'hyundai_i20'."""
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")


@st.cache_data(show_spinner=False)
def build_image_index(dirs, signature):
    """Map normalised file stems to image paths (JPG/JPEG/PNG/WEBP)."""
    index = {}
    rank = {ext: i for i, ext in enumerate(IMAGE_EXTENSIONS)}
    for folder in dirs:
        path = Path(folder)
        if not path.is_dir():
            continue
        for file in sorted(path.iterdir(), key=lambda f: rank.get(f.suffix.lower(), 99)):
            ext = file.suffix.lower()
            if not file.is_file() or ext not in rank:
                continue
            key = _norm_key(file.stem)
            if key and key != DEFAULT_IMAGE_NAME:
                index.setdefault(key, str(file))
    return index


def _image_index():
    sig = []
    for folder in IMAGE_DIRS:
        try:
            sig.append((str(folder), folder.stat().st_mtime))
        except OSError:
            sig.append((str(folder), 0))
    return build_image_index(tuple(str(f) for f in IMAGE_DIRS), tuple(sig))


def image_name_candidates(record):
    """Different spellings of this car's name, most specific first."""
    row = original_cars.loc[record]

    def get(column):
        if column in original_cars.columns:
            value = row[column]
            if value is not None and not pd.isna(value):
                text = str(value).strip()
                if text.lower() not in PLACEHOLDER_TEXT:
                    return text
        return ""

    name, variant = get("car_name"), get("variant")
    make, model = get("make"), get("model")
    raw = [
        name,
        f"{name} {variant}",
        f"{make} {model} {variant}",
        f"{make} {model}",
        f"{make}_{model}",
        model,
        f"{make} {name}",
    ]
    seen, keys = set(), []
    for text in raw:
        key = _norm_key(text)
        if key and key not in seen:
            seen.add(key)
            keys.append(key)
    return keys


def match_local_image(record):
    """Find the best local file for this car, or None."""
    index = _image_index()
    if not index:
        return None
    candidates = image_name_candidates(record)
    compact = {k.replace("_", ""): path for k, path in index.items()}

    # 1) exact name (also ignoring underscores: 'swiftdzire' == 'swift_dzire')
    for key in candidates:
        if key in index:
            return index[key]
        if key.replace("_", "") in compact:
            return compact[key.replace("_", "")]

    # 2) a file whose words appear, in order, inside the car's name
    #    ('hyundai_i20' matches 'hyundai_i20_magna_1_2'); longest file wins.
    #    More words win; on a tie, the one reaching further into the name
    #    (the model part) beats the brand-only part.
    for key in candidates:
        tokens = key.split("_")
        best, best_rank = None, (0, 0)
        for file_key, path in index.items():
            file_tokens = file_key.split("_")
            size = len(file_tokens)
            if len("".join(file_tokens)) < 4 or size > len(tokens):
                continue
            for start in range(len(tokens) - size + 1):
                if tokens[start:start + size] == file_tokens:
                    rank = (size, start + size)
                    if rank > best_rank:
                        best, best_rank = path, rank
                    break
        if best:
            return best
    return None


@st.cache_data(show_spinner=False)
def image_to_data_uri(path_str, mtime):
    """Local file -> resized base64 data URI (keeps the page light)."""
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
            img.thumbnail((1000, 680))
            buffer = io.BytesIO()
            img.save(buffer, "JPEG", quality=85)
            data, mime = buffer.getvalue(), "image/jpeg"
    except Exception:
        data = Path(path_str).read_bytes()
        mime = mimetypes.guess_type(path_str)[0] or "image/jpeg"
    return f"data:{mime};base64," + base64.b64encode(data).decode()


def dataset_image(record):
    """Reuse an image URL/path stored in the dataset, if one exists."""
    for column in original_cars.columns:
        lowered = str(column).lower()
        if not any(w in lowered for w in ("image", "img", "photo", "picture", "thumbnail")):
            continue
        value = original_cars.at[record, column]
        if value is None or pd.isna(value):
            continue
        text = str(value).strip()
        if text.lower().startswith(("https://", "http://")):
            return text
        for base in (PROJECT_DIR, Path.cwd()):
            path = (base / text)
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS:
                return image_to_data_uri(str(path), path.stat().st_mtime)
    return None


def _unsplash_tracking(url):
    if not url:
        return ""
    return f"{url}{'&' if '?' in url else '?'}utm_source=ai_autoinsight&utm_medium=referral"


@st.cache_data(ttl=3600, show_spinner=False)
def find_online_car_image(model_name, access_key):
    """Same Unsplash lookup Browse Cars uses (needs UNSPLASH_ACCESS_KEY)."""
    if requests is None or not model_name or not access_key:
        return None
    for query in (f"{model_name} car", f"{model_name} automobile"):
        try:
            response = requests.get(
                "https://api.unsplash.com/search/photos",
                params={"query": query, "per_page": 10, "orientation": "landscape"},
                headers={"Authorization": f"Client-ID {access_key}", "Accept-Version": "v1"},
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

            def score(photo):
                tags = photo.get("tags") or []
                meta = " ".join([
                    str(photo.get("alt_description") or ""),
                    str(photo.get("description") or ""),
                    " ".join(str(t.get("title") or "") for t in tags),
                ]).lower()
                return sum(1 for w in words if re.search(rf"\b{re.escape(w)}\b", meta))

            best = max(results, key=score)
            urls = best.get("urls", {})
            image_url = urls.get("regular") or urls.get("small")
            if not image_url or not image_url.startswith("https://"):
                continue
            user_info = best.get("user") or {}
            links = best.get("links") or {}
            return {
                "source": image_url,
                "photo_id": str(best.get("id", "")),
                "photographer": user_info.get("name") or "Unsplash photographer",
                "photographer_url": _unsplash_tracking((user_info.get("links") or {}).get("html", "")),
                "unsplash_url": _unsplash_tracking(links.get("html", "") or "https://unsplash.com"),
                "download_location": links.get("download_location", ""),
            }
        except (requests.RequestException, ValueError, TypeError):
            continue
    return None


def _track_unsplash(photo):
    """Unsplash asks apps to ping the download endpoint once per photo used."""
    if requests is None or not photo or not UNSPLASH_ACCESS_KEY:
        return
    photo_id, location = photo.get("photo_id"), photo.get("download_location")
    if not photo_id or not location:
        return
    tracked = st.session_state.setdefault("unsplash_tracked_ids", set())
    if photo_id in tracked:
        return
    try:
        if requests.get(
            location,
            headers={"Authorization": f"Client-ID {UNSPLASH_ACCESS_KEY}", "Accept-Version": "v1"},
            timeout=5,
        ).ok:
            tracked.add(photo_id)
    except requests.RequestException:
        pass


def resolve_car_image(record, name):
    """(image_src, credit_html, is_remote). Order: local file, dataset, Unsplash."""
    try:
        local = match_local_image(record)
        if local:
            return image_to_data_uri(local, Path(local).stat().st_mtime), "", False
    except Exception:
        pass
    try:
        from_dataset = dataset_image(record)
        if from_dataset:
            return from_dataset, "", from_dataset.startswith("http")
    except Exception:
        pass
    online = find_online_car_image(name, UNSPLASH_ACCESS_KEY)
    if online:
        _track_unsplash(online)
        who = esc(online.get("photographer", "Unsplash photographer"))
        who_url = online.get("photographer_url", "")
        who_html = (
            f'<a href="{esc(who_url)}" target="_blank" rel="noopener noreferrer">{who}</a>'
            if who_url else who
        )
        credit = (
            f'Illustrative photo · {who_html} · '
            f'<a href="{esc(online.get("unsplash_url", ""))}" target="_blank" '
            f'rel="noopener noreferrer">Unsplash</a>'
        )
        return online["source"], credit, True
    return None, "", False


def car_visual_html(record, name):
    src, credit, remote = resolve_car_image(record, name)
    if not src:
        return f'<div class="pi-photo">{PLACEHOLDER_SVG}</div>'
    # Remote photos keep the neutral illustration underneath, so a failed load
    # shows the clean fallback (empty alt = no broken-image icon).
    under = PLACEHOLDER_SVG if remote else ""
    alt = "" if remote else esc(name)
    credit_html = f'<div class="pi-credit">{credit}</div>' if credit else ""
    return (
        f'<div class="pi-photo">{under}'
        f'<img src="{esc(src)}" alt="{alt}" loading="lazy" referrerpolicy="no-referrer"/>'
        f"</div>{credit_html}"
    )


# =========================================================
# FILTER SETUP
# =========================================================
FILTER_SPECS = [
    ("brand", "Brand", "pi_brand", "All brands"),
    ("body", "Body type", "pi_body", "All types"),
    ("fuel", "Fuel type", "pi_fuel", "All fuel types"),
    ("trans", "Transmission", "pi_trans", "All transmissions"),
    ("city", "City", "pi_city", "All cities"),
]
active_specs = [spec for spec in FILTER_SPECS if option_lists.get(spec[0])]

price_values = catalog["price"].dropna()
budget_available = not price_values.empty
if budget_available:
    budget_min = float(np.floor(price_values.min() / 1e5))
    top = price_values.quantile(0.99) if len(price_values) >= 100 else price_values.max()
    budget_max = float(np.ceil(top / 1e5))
    if budget_max <= budget_min:
        budget_max = budget_min + 1.0
    span = budget_max - budget_min
    budget_step = 0.25 if span <= 10 else 0.5 if span <= 40 else 1.0 if span <= 150 else 5.0

defaults = {"pi_search": ""}
for _, _, key, all_label in active_specs:
    defaults[key] = all_label
if budget_available:
    defaults["pi_budget"] = (budget_min, budget_max)

# Seed widget state once (widgets below use keys only, no separate defaults).
for _key, _value in defaults.items():
    st.session_state.setdefault(_key, _value)
_budget_state = st.session_state.get("pi_budget")
if budget_available and not (isinstance(_budget_state, (tuple, list)) and len(_budget_state) == 2):
    st.session_state["pi_budget"] = (budget_min, budget_max)


def match_option(column, value):
    for option in option_lists.get(column, []):
        if option.lower() == str(value).lower():
            return option
    return None


def view_similar(record):
    """Filter the finder to cars like this one (same brand and fuel)."""
    car = catalog.loc[record]
    clear_filters(defaults)
    brand = match_option("brand", car["brand"])
    fuel = match_option("fuel", car["fuel"])
    if brand and "pi_brand" in defaults:
        st.session_state["pi_brand"] = brand
    if fuel and "pi_fuel" in defaults:
        st.session_state["pi_fuel"] = fuel
    st.session_state["pi_finder_open"] = True


# =========================================================
# FINDER  (search + filters + list of matching cars)
# =========================================================
SORT_OPTIONS = {
    "Default order": None,
    "Price: low to high": ("price", True),
    "Price: high to low": ("price", False),
    "Newest first": ("year", False),
    "Lowest kilometres": ("kms", True),
}


def render_finder(selected, expanded):
    with st.expander("Find a car" if selected is None else "Find another car", expanded=expanded):
        search_col, clear_col = st.columns([5, 1])
        with search_col:
            search_text = st.text_input(
                "Search cars",
                placeholder="Search by car name, brand, or model...",
                key="pi_search",
                label_visibility="collapsed",
            )

        picks = {}
        for start in range(0, len(active_specs), 3):
            columns = st.columns(3)
            for column_box, (column, label, key, all_label) in zip(
                columns, active_specs[start:start + 3]
            ):
                with column_box:
                    choice = st.selectbox(label, [all_label] + option_lists[column], key=key)
                    picks[column] = None if choice == all_label else choice

        budget_lo = budget_hi = None
        if budget_available:
            selected_range = st.slider(
                "Budget (listed price)",
                min_value=budget_min,
                max_value=budget_max,
                step=budget_step,
                format="₹%.2f lakh" if budget_step < 0.5 else "₹%.1f lakh",
                key="pi_budget",
                help="Based on the price recorded for each car in our data.",
            )
            if isinstance(selected_range, (tuple, list)) and len(selected_range) == 2:
                low, high = map(float, selected_range)
            else:
                low, high = budget_min, budget_max
            budget_lo = low if low > budget_min + 1e-9 else None
            budget_hi = high if high < budget_max - 1e-9 else None
        else:
            st.caption("Budget filtering is unavailable because prices are missing.")

        chips = []
        if search_text.strip():
            chips.append(f"“{search_text.strip()}”")
        chips.extend(picked for picked in picks.values() if picked)
        if budget_lo is not None and budget_hi is not None:
            chips.append(f"₹{budget_lo:g}–{budget_hi:g} lakh")
        elif budget_lo is not None:
            chips.append(f"₹{budget_lo:g} lakh and above")
        elif budget_hi is not None:
            chips.append(f"Up to ₹{budget_hi:g} lakh")

        with clear_col:
            st.button(
                "Clear all",
                key="pi_clear_all",
                on_click=clear_filters,
                args=(defaults,),
                disabled=not chips,
                use_container_width=True,
            )
        if chips:
            render_html("".join(f'<span class="pi-chip">{esc(c)}</span>' for c in chips))

        results = apply_filters(catalog, search_text, picks, budget_lo, budget_hi)

        count_col, sort_col = st.columns([1.2, 1])
        with count_col:
            total = len(results)
            st.markdown(f"**{total:,} car{'s' if total != 1 else ''} found**")
        with sort_col:
            sort_choice = st.selectbox(
                "Sort by", list(SORT_OPTIONS), key="pi_sort", label_visibility="collapsed"
            )

        sort_rule = SORT_OPTIONS[sort_choice]
        if sort_rule is not None and not results.empty:
            results = results.sort_values(
                sort_rule[0], ascending=sort_rule[1], na_position="last", kind="mergesort"
            )

        if results.empty:
            render_html(
                """
                <div class="pi-empty"><b>No cars match your search</b>
                Try a shorter name, another spelling, or remove a filter or two.</div>
                """
            )
            st.button(
                "Clear search and filters",
                key="pi_clear_empty",
                on_click=clear_filters,
                args=(defaults,),
            )
            return

        try:
            box = st.container(height=560, border=False)
        except TypeError:  # older Streamlit without fixed-height containers
            box = st.container()
        with box:
            for record, row in results.head(MAX_RESULTS).iterrows():
                is_selected = record == selected
                card_class = "pi-car pi-car--selected" if is_selected else "pi-car"
                variant_html = (
                    "<div class='pi-car-variant'>" + esc(row["variant"]) + "</div>"
                    if row["variant"] else ""
                )
                price_html = (
                    f"<div class='pi-car-price'><small>Recorded price</small>"
                    f"{esc(format_price(row['price']))}</div>"
                    if to_float(row["price"]) is not None else ""
                )
                year_text = int(row["year"]) if to_float(row["year"]) is not None else ""
                kms_text = (
                    f"{indian_number(row['kms'])} km"
                    if to_float(row["kms"]) is not None else ""
                )
                render_html(
                    f"""
                    <div class="{card_class}">
                        <div class="pi-car-top">
                            <div>
                                <div class="pi-car-name">{esc(row['name'] or 'Car')}</div>
                                {variant_html}
                            </div>
                            {price_html}
                        </div>
                        <div class="pi-car-meta">{esc(join_bits(year_text, row['fuel'], row['trans']))}</div>
                        <div class="pi-car-meta">{esc(join_bits(kms_text, row['city']))}</div>
                    </div>
                    """
                )
                st.button(
                    "Selected" if is_selected else "Check this car",
                    key=f"pi_pick_{record}",
                    on_click=select_car,
                    args=(record,),
                    disabled=is_selected,
                    use_container_width=True,
                )
        if total > MAX_RESULTS:
            st.caption(
                f"Showing the first {MAX_RESULTS} cars. Use search or filters "
                "to narrow the list."
            )


# =========================================================
# PAGE
# =========================================================
selected = valid_record(st.session_state.get("selected_car_record"), TOTAL_CARS)
saved = get_saved_result(selected) if selected is not None else None

render_html(
    f"""<div class="pi-title">{"Price Prediction Result" if saved else "Price Prediction"}</div>"""
)

if selected is None:
    render_finder(selected, expanded=True)
    render_html(
        """
        <div class="pi-empty"><b>Pick a car to get started</b>
        Choose “Check this car” on any result to see its details and
        estimate its price.</div>
        """
    )
else:
    car = catalog.loc[selected]

    left_col, right_col = st.columns([1, 1.65], gap="large")

    # ------------------------- left card -------------------------
    with left_col:
        with st.container(key="pi-left"):
            year_text = str(int(car["year"])) if to_float(car["year"]) is not None else ""
            sub_line = join_bits(year_text, car["fuel"], car["trans"])
            kms_text = (
                f"{indian_number(car['kms'])} km" if to_float(car["kms"]) is not None else ""
            )
            extra_line = join_bits(car["variant"], kms_text, owners_text(car["owners"]), car["city"])
            render_html(
                f"""
                {car_visual_html(selected, car['name'])}
                <div class="pi-car-title">{esc(car['name'] or 'Selected car')}</div>
                <div class="pi-car-sub">{esc(sub_line)}</div>
                <div class="pi-car-extra">{esc(extra_line)}</div>
                """
            )

    # ------------------------- right card ------------------------
    with right_col:
        with st.container(key="pi-right"):
            if saved is None:
                render_html(
                    """
                    <div class="pi-price-label">Estimated Price</div>
                    <div class="pi-prompt">Your trained price model will estimate what
                    this car is worth based on its age, kilometres driven, model
                    and other details.</div>
                    """
                )
                st.button(
                    "Estimate Car Price",
                    key="pi_estimate",
                    type="primary",
                    use_container_width=True,
                    on_click=run_estimate,
                    args=(selected,),
                )
                if st.session_state.get("pi_error"):
                    st.error(
                        "We couldn't estimate this car's price because some of "
                        "its details are missing or unusable."
                    )
                    with st.expander("Details for the developer"):
                        st.code(st.session_state["pi_error"])
            else:
                estimate = float(saved["prediction"])
                recorded = to_float(saved.get("actual_price"))
                shown = round(estimate / 1000.0) * 1000

                render_html(
                    f"""
                    <div class="pi-price-label">Estimated Price</div>
                    <div class="pi-price-amount">₹ {esc(indian_number(shown))}</div>
                    <div class="pi-pill">± {esc(format_price(MODEL_MAE))} typical model error</div>
                    """
                )

                insight_col, chart_col = st.columns([1, 1], gap="large")
                with insight_col:
                    ticks = (
                        '<span class="pi-tick"><svg viewBox="0 0 24 24" width="18" height="18">'
                        '<path d="M5 12.5l4.2 4.2L19 7" fill="none" stroke="#fff" '
                        'stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
                        "</svg></span>"
                    )
                    rows = "".join(
                        f'<div class="pi-insight">{ticks}<div>{esc(text)}</div></div>'
                        for text in build_insights(selected, estimate, recorded)
                    )
                    render_html(f'<div class="pi-section">Price Insights</div>{rows}')
                    st.button(
                        "View Similar Cars  →",
                        key="pi_similar",
                        on_click=view_similar,
                        args=(selected,),
                        use_container_width=True,
                    )
                with chart_col:
                    fig, trend_label = trend_figure(selected, estimate)
                    if fig is not None:
                        st.plotly_chart(
                            fig, use_container_width=True, config={"displayModeBar": False}
                        )
                        render_html(
                            f"""<div class="pi-chart-cap">Median recorded price by model
                            year · {esc(trend_label)} · ◆ this estimate</div>"""
                        )

                render_html(
                    """
                    <div class="pi-note">This estimate is indicative only. Actual
                    prices vary with the car's condition, location, negotiation and
                    market demand. The typical error is the model's average
                    miss on test data, not a guaranteed range. Recorded prices are
                    past prices from our data, not guaranteed current market prices.</div>
                    """
                )

    # ---- What affects this car's price? (SHAP, unchanged behaviour) ----
    if saved is not None:
        estimate = float(saved["prediction"])
        factors_store = st.session_state.setdefault("pi_factors", {})
        cached = factors_store.get(selected)
        with st.expander("What affects this car's price?", expanded=cached is not None):
            if cached is None:
                st.caption("See which details of this car moved the estimate the most.")
                if st.button("Show the main factors", key="pi_factors_btn"):
                    with st.spinner("Looking at this car's details..."):
                        factors_store[selected] = compute_factors(selected, estimate)
                    st.rerun()
            else:
                render_factors(cached)

    open_finder = bool(st.session_state.pop("pi_finder_open", False))
    render_finder(selected, expanded=open_finder)


# =========================================================
# EXPLORE MORE FOR THIS CAR
# =========================================================
if selected is not None:
    car = catalog.loc[selected]
    original_car = original_cars.loc[selected]

    # Preserve selected car details for connected pages.
    selected_car_context = {
        "record_id": int(selected),
        "name": str(car["name"] or "Selected car"),
        "price": to_float(car["price"]),
        "year": to_float(car["year"]),
        "kms": to_float(car["kms"]),
        "fuel": str(car["fuel"] or ""),
        "transmission": str(car["trans"] or ""),
        "city": str(car["city"] or ""),
        "variant": str(car["variant"] or ""),
        "owners": to_float(car["owners"]),
        "brand": str(car["brand"] or ""),
        "body_type": str(car["body"] or ""),
    }

    st.markdown("---")
    st.markdown("### Explore More for This Car")
    st.caption(
        f"Continue exploring {selected_car_context['name']} "
        "with more AI-powered insights."
    )

    care_col, advisor_col, browse_col, map_col = st.columns(4, gap="medium")

    with care_col:
        if st.button(
            "Car Care & Resale",
            key="pi_go_maintenance",
            use_container_width=True,
        ):
            st.session_state["selected_car_record"] = int(selected)
            st.session_state["selected_car_for_maintenance"] = (
                selected_car_context.copy()
            )
            st.session_state["ai_autoinsight_selected_car"] = (
                selected_car_context.copy()
            )
            st.switch_page("pages/maintenance.py")

    with advisor_col:
        if st.button(
            "AI Car Advisor",
            key="pi_go_advisor",
            type="primary",
            use_container_width=True,
        ):
            st.session_state["selected_car_record"] = int(selected)
            st.session_state["ai_autoinsight_selected_car"] = (
                selected_car_context.copy()
            )
            st.session_state["selected_car_for_prediction"] = (
                selected_car_context.copy()
            )
            st.switch_page("pages/ai_advisor.py")

    with browse_col:
        if st.button(
            "Browse Cars",
            key="pi_go_browse",
            use_container_width=True,
        ):
            st.session_state["selected_car_record"] = int(selected)
            st.session_state["ai_autoinsight_selected_car"] = (
                selected_car_context.copy()
            )
            st.switch_page("pages/discover_cars.py")

    with map_col:
        car_city = selected_car_context["city"].strip()

        if st.button(
            "Find Nearby Dealers",
            key="pi_go_map",
            use_container_width=True,
            disabled=not bool(car_city),
            help=(
                "Find dealers near this car's city."
                if car_city
                else "Location is unavailable for this car."
            ),
        ):
            st.session_state["selected_car_record"] = int(selected)

            st.session_state["map_context"] = {
                "purpose": "find",
                "sub": "dealer",
                "city": car_city,
                "selected_car_record": int(selected),
                "selected_car_name": selected_car_context["name"],
            }

            st.switch_page("pages/map_view.py")

    if not selected_car_context["city"].strip():
        st.caption(
            "Nearby dealer search is unavailable because this car has no "
            "recorded city."
        )

# =========================================================
# RECENTLY CHECKED
# =========================================================
recent = []
seen = set()
for item in reversed(get_history()):
    record = int(item["record_index"])
    if record not in seen:
        seen.add(record)
        recent.append(item)
    if len(recent) == RECENT_SHOWN:
        break

if recent:
    st.markdown("---")
    head_col, clear_recent_col = st.columns([4, 1])
    with head_col:
        st.markdown("#### Recently checked")
    with clear_recent_col:
        st.button("Clear list", key="pi_clear_recent", on_click=clear_history,
                  use_container_width=True)

    recent_columns = st.columns(RECENT_SHOWN)
    for column_box, item in zip(recent_columns, recent):
        record = int(item["record_index"])
        with column_box:
            render_html(
                f"""
                <div class="pi-car">
                    <div class="pi-car-name">{esc(item.get('car_name') or 'Car')}</div>
                    <div class="pi-car-meta">Estimate</div>
                    <div class="pi-car-price" style="text-align:left;">{esc(format_price(item['prediction']))}</div>
                </div>
                """
            )
            st.button("View", key=f"pi_recent_{record}", on_click=select_car,
                      args=(record,), use_container_width=True)

# =========================================================
# FOOTER  (unchanged)
# =========================================================
footer()