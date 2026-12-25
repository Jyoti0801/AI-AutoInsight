import os
import sys
import re
import io
import json
import html
import base64
from datetime import datetime, timezone
from pathlib import Path

sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
)

import streamlit as st
import streamlit.components.v1 as components
import pandas as pd

from database.db import (
    users_collection,
    admins_collection,
    hash_password,
)
from database.data_loader import load_dataset, model_status
from database.nebula import inject_theme

try:
    from database.nebula import top_nav
except ImportError:  # keeps the page working if the shared navbar is renamed
    top_nav = None

try:
    from database.nebula import find_hero_image
except ImportError:
    find_hero_image = None

try:
    import plotly.express as px
    import plotly.graph_objects as go
    PLOTLY_AVAILABLE = True
except ImportError:
    PLOTLY_AVAILABLE = False


# =========================================================
# CONFIGURATION
# =========================================================
st.set_page_config(
    page_title="Admin Dashboard | AI-AutoInsight",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme()

EMAIL_REGEX = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

# AI-AutoInsight palette
FOREST = "#064E43"
FOREST_DEEP = "#04382F"
FOREST_SOFT = "#0B6B5C"
GOLD = "#D9BC82"
GOLD_SOFT = "#F3E8CF"
PEARL = "#FFFFFF"
PAGE_BG = "#E9EFEB"
MINT = "#E6F2EC"
TEXT = "#1F2A27"
MUTED = "#6E7C77"
BORDER = "#D3DED7"

CHART_COLORS = [FOREST, GOLD, "#2E9C86", "#7CC4B0", "#A9895A", "#B9D8CD"]

# Optional collections created/used by the dashboard
AUDIT_COLLECTION_NAME = "admin_audit_logs"

# Existing collections the dashboard will look for (it never creates them).
PREDICTION_COLLECTION_CANDIDATES = (
    "prediction_history", "predictions", "price_predictions",
    "prediction_logs", "history",
)
FEEDBACK_COLLECTION_CANDIDATES = (
    "feedback", "feedbacks", "enquiries", "inquiries",
    "contact_messages", "contacts", "messages", "reviews",
)
LISTING_COLLECTION_CANDIDATES = (
    "listings", "user_listings", "seller_listings", "sell_requests",
    "cars", "my_garage", "garage",
)

# Verified evaluation results for the price model. Leave a value as None
# unless it comes from your real evaluation. Example:
#   {"MAE": 51438.83, "RMSE": None, "R2": None}
# A JSON file with the same keys at models/price_model_metrics.json (or
# models/metrics.json) is also picked up automatically.
PRICE_MODEL_METRICS_FALLBACK = {"MAE": None, "RMSE": None, "R2": None}

SECTIONS = [
    ("Overview", "▦", "Overview",
     "Monitor platform performance, manage users and gain insights from real data."),
    ("User Management", "☺", "User Management",
     "Search, review and manage registered accounts."),
    ("Vehicle Management", "▣", "Vehicle Management",
     "Browse the vehicle records the platform's models and pages use."),
    ("Platform Analytics", "◔", "Platform Analytics",
     "Understand registrations and vehicle data distributions."),
    ("AI & Model Monitoring", "✧", "AI & Model Monitoring",
     "Check model files, datasets and recorded evaluation metrics."),
    ("Enquiries & Feedback", "✉", "Enquiries & Feedback",
     "Review customer enquiries and feedback, where they are stored."),
    ("Reports", "▤", "Reports",
     "Download reports generated from live records."),
    ("Admin Management", "♚", "Admin Management",
     "Manage administrator accounts."),
    ("Settings", "⚙", "Settings",
     "Your admin profile and platform information."),
    ("Activity Logs", "☰", "Activity Logs",
     "Audit trail of administrative actions."),
]
SECTION_NAMES = [s[0] for s in SECTIONS]
# Equal-width icons for the sidebar buttons
NAV_ICONS = {
    "Overview": ":material/dashboard:",
    "User Management": ":material/group:",
    "Vehicle Management": ":material/directions_car:",
    "Platform Analytics": ":material/bar_chart:",
    "AI & Model Monitoring": ":material/monitoring:",
    "Enquiries & Feedback": ":material/mail:",
    "Reports": ":material/description:",
    "Admin Management": ":material/shield_person:",
    "Settings": ":material/settings:",
    "Activity Logs": ":material/history:",
}
SECTION_META = {s[0]: s for s in SECTIONS}

PAGE_SIZE_OPTIONS = [10, 25, 50, 100]


# =========================================================
# AUTHENTICATION (existing session conventions, unchanged)
# =========================================================
current_user = st.session_state.get("user") or {}
if not isinstance(current_user, dict):
    current_user = {}

current_role = (
    current_user.get("role")
    or st.session_state.get("role")
    or st.session_state.get("user_type")
)
current_role = str(current_role or "").lower()

if not st.session_state.get("logged_in") or current_role not in (
    "admin", "administrator"
):
    st.error("Please sign in using the Admin option on the login page.")
    if st.button("Go to Login", type="primary"):
        st.switch_page("pages/login.py")
    st.stop()

admin_name = (
    current_user.get("full_name")
    or current_user.get("name")
    or "Administrator"
)
safe_admin_name = html.escape(str(admin_name))
admin_email = str(current_user.get("email") or "").strip().lower()
admin_username = str(current_user.get("username") or "").strip()
admin_initial = html.escape(str(admin_name).strip()[:1].upper() or "A")


# =========================================================
# STYLES
# =========================================================
def hero_image_data_uri():
    """Return a small base64 data URI of the project's hero photo, or ''."""
    if find_hero_image is None:
        return ""
    try:
        path = find_hero_image()
        if not path:
            return ""
        return _encode_image(str(path), os.path.getmtime(str(path)))
    except Exception:
        return ""


@st.cache_data(show_spinner=False)
def _encode_image(path, mtime):
    from PIL import Image

    with Image.open(path) as img:
        img = img.convert("RGB")
        img.thumbnail((1100, 600))
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=82)
    encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{encoded}"


# Layout rules for this page only. The shared navbar on other pages is unaffected.
ADMIN_LAYOUT_CSS = """
/* ---------- Main content spacing ---------- */
/* Style-only blocks should not add vertical gaps above the page. */
.stMain [data-testid="stElementContainer"]:has([data-testid="stMarkdownContainer"] > style:only-child) {
    display: none;
}
.stMain .block-container { padding-top: 0 !important; }

/* ---------- Navbar: compact and aligned ---------- */
.st-key-nd_main_nav { gap: 0 !important; }
.st-key-nd_nav_top_row { padding-bottom: 8px !important; }
.st-key-nd_nav_bottom_row { padding: 4px 0 !important; }
.st-key-nd_main_nav [data-testid="stMarkdownContainer"] { margin-bottom: 0 !important; }
.st-key-nd_main_nav .stButton > button:hover { transform: none !important; }
.st-key-nd_nav_bottom_row [data-testid="stButton"] button {
    height: 36px !important; min-height: 36px !important;
}

@media (min-width: 769px) {
    /* Flush, full-width bar: nothing scrolls past its edges and it
       lines up with the sidebar underneath. */
    .st-key-nd_main_nav {
        top: 0 !important; left: 0 !important; transform: none !important;
        width: 100% !important; max-width: none !important;
        box-sizing: border-box !important;
        padding: 10px 24px 0 !important;
        border-width: 0 0 1px 0 !important; border-radius: 0 !important;
        box-shadow: 0 3px 12px rgba(6,78,67,.08) !important;
    }
    /* Account buttons: compact, grouped on the right */
    .st-key-nd_nav_top_row [data-testid="stColumn"] [data-testid="stHorizontalBlock"] {
        justify-content: flex-end !important;
    }
    .st-key-nd_nav_top_row [data-testid="stColumn"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        flex: 0 0 128px !important; width: 128px !important; min-width: 0 !important;
    }
    .st-key-nd_nav_top_row .stButton > button {
        height: 38px !important; min-height: 38px !important;
    }
    /* Links: evenly sized, on the same right edge as the account buttons
       so the More menu still opens under "More" */
    .st-key-nd_nav_bottom_row [data-testid="stHorizontalBlock"] {
        justify-content: flex-end !important;
    }
    .st-key-nd_nav_bottom_row [data-testid="stColumn"] {
        flex: 0 1 128px !important; width: 128px !important; min-width: 0 !important;
    }

    /* ---------- Sidebar: directly below the navbar ----------
       --adm-nav-bottom is measured from the live navbar. */
    .nd-nav-spacer { height: var(--adm-nav-bottom, 112px) !important; }

    section[data-testid="stSidebar"] {
        margin-top: var(--adm-nav-bottom, 112px) !important;
        height: calc(100vh - var(--adm-nav-bottom, 112px)) !important;
        height: calc(100dvh - var(--adm-nav-bottom, 112px)) !important;
        min-height: 0 !important;
        width: 264px !important; min-width: 264px !important; max-width: 264px !important;
        box-shadow: 3px 0 14px rgba(4,56,47,.10);
    }
    /* Keep it open: the shared theme hides Streamlit's header, so a
       collapsed sidebar may not be reopenable. */
    section[data-testid="stSidebar"][aria-expanded="false"] {
        margin-left: 0 !important;
        transform: none !important;
        visibility: visible !important;
    }
    /* Empty once the collapse button is hidden; it caused the blank top area */
    [data-testid="stSidebarHeader"] { display: none !important; }
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        overflow-y: auto !important;
        scrollbar-width: thin;
        scrollbar-color: rgba(255,255,255,.25) transparent;
    }
}

/* Mobile: a stacked navbar is too tall to stay fixed, so let it scroll away */
@media (max-width: 768px) {
    .st-key-nd_main_nav {
        position: relative !important; top: 0 !important; left: 0 !important;
        transform: none !important; width: 100% !important;
        box-sizing: border-box !important; z-index: 10 !important;
    }
    .nd-nav-spacer { height: 0 !important; }
}

/* ---------- Sidebar contents ---------- */
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
    padding: 14px 14px 18px !important;
}
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 4px !important; }
[data-testid="stSidebar"] .adm-brand {
    padding: 0 4px 12px; margin-bottom: 4px;
    border-bottom: 1px solid rgba(255,255,255,.12);
}
[data-testid="stSidebar"] .stButton > button {
    width: 100%; height: 38px; min-height: 38px;
    padding: 0 12px !important; border-radius: 10px;
}
/* Left-align icon + label (Streamlit centres an inner wrapper) */
[data-testid="stSidebar"] .stButton > button > div,
[data-testid="stSidebar"] .stButton > button > div > span {
    width: 100%; justify-content: flex-start !important; gap: 10px;
}
[data-testid="stSidebar"] .stButton > button p {
    margin: 0; font-size: 13.5px; white-space: nowrap;
}
[data-testid="stSidebar"] .adm-side-card { margin: 10px 0 4px; }
.st-key-adm_refresh {
    border-top: 1px solid rgba(255,255,255,.12); padding-top: 8px;
}

/* ---------- Select boxes stay light, matching the cards ---------- */
.stMain [data-testid="stSelectbox"] > div:not(label),
.stMain [data-testid="stSelectbox"] > div:not(label) * {
    background-color: #FFFFFF !important;
    color: #1F2A27 !important;
}
"""


def inject_admin_css():
    st.markdown(
        f"""
        <style>
        .stApp {{ background: {PAGE_BG}; }}
        [data-testid="stSidebarNav"] {{ display: none; }}

        .block-container {{
            max-width: 1500px;
            padding: 1rem 2rem 3rem;
        }}

        /* ---------- Sidebar ---------- */
        [data-testid="stSidebar"] {{
            background: linear-gradient(180deg, {FOREST} 0%, {FOREST_DEEP} 100%);
            border-right: none;
            min-width: 280px;
        }}
        [data-testid="stSidebar"] * {{ color: #E9F1EE; }}
        [data-testid="stSidebar"] .stButton > button {{
            background: transparent;
            border: 1px solid transparent;
            color: #E9F1EE !important;
            justify-content: flex-start;
            text-align: left;
            font-weight: 600;
            font-size: 14px;
            padding: .55rem .9rem;
            border-radius: 12px;
            box-shadow: none;
        }}
        [data-testid="stSidebar"] .stButton > button:hover {{
            background: rgba(255,255,255,.09);
            border-color: transparent;
            transform: none;
        }}
        [data-testid="stSidebar"] .stButton > button[kind="primary"],
        [data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-primary"] {{
            background: {GOLD};
            color: {FOREST_DEEP} !important;
            border-color: {GOLD};
        }}
        [data-testid="stSidebar"] .stButton > button[kind="primary"] *,
        [data-testid="stSidebar"] .stButton > button[data-testid="stBaseButton-primary"] * {{
            color: {FOREST_DEEP} !important;
        }}
        [data-testid="stSidebar"] .stButton > button p {{
            text-align: left; width: 100%;
        }}
        .adm-brand {{
            display:flex; align-items:center; gap:12px; padding: 6px 4px 18px;
        }}
        .adm-brand-mark {{
            width:46px; height:46px; border-radius:14px;
            background: rgba(217,188,130,.16);
            border: 1px solid rgba(217,188,130,.55);
            display:flex; align-items:center; justify-content:center;
            font-size:24px; color:{GOLD};
        }}
        .adm-brand-title {{ font-size:19px; font-weight:800; color:#fff; }}
        .adm-brand-sub {{ font-size:11px; color:#B8CCC5; margin-top:2px; }}
        .adm-side-card {{
            border:1px solid rgba(255,255,255,.16); border-radius:14px;
            padding:12px 14px; background: rgba(255,255,255,.05);
            margin-top:14px;
        }}
        .adm-dot {{
            display:inline-block; width:9px; height:9px; border-radius:50%;
            margin-right:8px;
        }}

        /* ---------- Top header ---------- */
        .adm-topbar {{
            display:flex; justify-content:space-between; align-items:center;
            gap:16px; flex-wrap:wrap; margin: 6px 0 14px;
        }}
        .adm-crumb {{ color:{MUTED}; font-size:13px; }}
        .adm-profile {{
            display:flex; align-items:center; gap:12px;
            background:{PEARL}; border:1px solid {BORDER};
            border-radius:999px; padding:6px 16px 6px 7px;
        }}
        .adm-avatar {{
            width:36px; height:36px; border-radius:50%;
            background:{FOREST}; color:#fff; font-weight:800;
            display:flex; align-items:center; justify-content:center;
        }}
        .adm-profile-name {{ font-size:13px; font-weight:700; color:{TEXT}; line-height:1.2; }}
        .adm-profile-role {{ font-size:11px; color:{MUTED}; }}

        /* ---------- Hero ---------- */
        .adm-hero {{
            position:relative; overflow:hidden; border-radius:22px;
            padding:34px 38px; margin-bottom:20px; min-height:170px;
            background: linear-gradient(110deg, {FOREST_DEEP} 0%, {FOREST} 55%, {FOREST_SOFT} 100%);
            color:#fff;
        }}
        .adm-hero-photo {{
            position:absolute; top:0; right:0; bottom:0; width:46%;
            background-size:cover; background-position:center;
            -webkit-mask-image: linear-gradient(90deg, transparent, #000 45%);
            mask-image: linear-gradient(90deg, transparent, #000 45%);
            opacity:.9;
        }}
        .adm-hero-inner {{ position:relative; z-index:2; max-width:62%; }}
        .adm-welcome {{
            display:inline-block; background: rgba(217,188,130,.18);
            border:1px solid rgba(217,188,130,.55); color:{GOLD_SOFT};
            padding:5px 13px; border-radius:999px; font-size:12px; font-weight:700;
            margin-bottom:12px;
        }}
        .adm-hero h1 {{
            color:#fff !important; font-size: clamp(24px, 3vw, 38px);
            font-weight:800; margin:0 0 8px; letter-spacing:-1px;
        }}
        .adm-hero h1 span {{ color:#fff; }}
        .adm-hero h1 span.adm-accent {{ color:{GOLD}; }}
        .adm-hero p {{ color:#D8E6E1; font-size:14px; margin:0; line-height:1.6; }}

        /* ---------- Cards ---------- */
        .adm-card {{
            background:{PEARL}; border:1px solid {BORDER};
            border-radius:18px; padding:18px 20px;
            box-shadow: 0 6px 20px rgba(6,78,67,.05);
        }}
        .adm-card-title {{
            font-size:16px; font-weight:800; color:{TEXT}; margin-bottom:2px;
        }}
        .adm-card-sub {{ font-size:12px; color:{MUTED}; margin-bottom:10px; }}

        .adm-kpi {{
            display:flex; align-items:center; gap:16px;
            background:{PEARL}; border:1px solid {BORDER};
            border-radius:18px; padding:18px 20px; min-height:112px;
            box-shadow: 0 6px 20px rgba(6,78,67,.05);
        }}
        .adm-kpi-icon {{
            width:58px; height:58px; border-radius:50%; flex:0 0 58px;
            display:flex; align-items:center; justify-content:center;
            font-size:25px; background:{MINT}; color:{FOREST};
        }}
        .adm-kpi-icon.gold {{ background:{GOLD_SOFT}; color:#8A6B2C; }}
        .adm-kpi-label {{ font-size:13px; font-weight:700; color:{TEXT}; }}
        .adm-kpi-value {{
            font-size:29px; font-weight:800; color:{FOREST}; line-height:1.15;
        }}
        .adm-kpi-note {{ font-size:12px; color:{MUTED}; }}

        .adm-pill {{
            display:inline-block; padding:3px 11px; border-radius:999px;
            font-size:11px; font-weight:700; background:{MINT}; color:{FOREST};
        }}
        .adm-pill.gold {{ background:{GOLD_SOFT}; color:#7A5C1E; }}
        .adm-pill.red {{ background:#FBE9E7; color:#A5382B; }}

        .adm-insights {{
            display:flex; flex-wrap:wrap; gap:0; background:{PEARL};
            border:1px solid {BORDER}; border-radius:18px; padding:14px 8px;
            box-shadow: 0 6px 20px rgba(6,78,67,.05); margin-top:6px;
        }}
        .adm-insight {{
            flex:1 1 200px; padding:6px 18px; border-left:1px solid {BORDER};
        }}
        .adm-insight:first-child {{
            border-left:none; flex:0 0 150px; display:flex; align-items:center;
            font-size:18px; font-weight:800; color:{TEXT};
        }}
        .adm-insight b {{ display:block; font-size:13px; color:{TEXT}; }}
        .adm-insight span {{ font-size:12px; color:{MUTED}; }}

        .adm-mini-table {{ width:100%; border-collapse:collapse; font-size:13px; }}
        .adm-mini-table th {{
            text-align:left; color:{MUTED}; font-weight:700; font-size:12px;
            padding:8px 6px; border-bottom:1px solid {BORDER}; background:#FAFBF9;
        }}
        .adm-mini-table td {{
            padding:9px 6px; border-bottom:1px solid #F0F3EF; color:{TEXT};
        }}

        .adm-note {{
            border:1px dashed {GOLD}; background:#FFFBF1; color:#6B5420;
            border-radius:14px; padding:13px 16px; font-size:13px; margin:8px 0;
        }}
        .adm-empty {{
            text-align:center; padding:34px 20px; color:{MUTED};
            background:{PEARL}; border:1px dashed {BORDER}; border-radius:18px;
        }}
        .adm-empty h4 {{ color:{TEXT}; margin:6px 0; }}

        /* ---------- Streamlit widget polish ---------- */
        .stMain div.stButton > button[kind="primary"],
        .stMain div.stDownloadButton > button[kind="primary"],
        .stMain div.stButton > button[data-testid="stBaseButton-primary"],
        .stMain div.stDownloadButton > button[data-testid="stBaseButton-primary"] {{
            background:{FOREST}; border-color:{FOREST}; color:#fff;
        }}
        div.stDownloadButton > button {{
            border-radius:10px; font-weight:700;
        }}
        .stTextInput input, .stNumberInput input, .stTextArea textarea,
        .stDateInput input {{
            background:#fff !important; border-color:{BORDER} !important;
        }}
        div[data-baseweb="select"] > div {{
            background:#fff !important; border-color:{BORDER} !important;
        }}
        div[data-testid="stDataFrame"] {{
            border:1px solid {BORDER}; border-radius:14px; overflow:hidden;
        }}
        [data-testid="stMetric"] {{
            background:{PEARL}; border:1px solid {BORDER}; border-radius:14px;
        }}
        div[data-testid="stTabs"] button[aria-selected="true"] {{ color:{FOREST}; }}
        div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{
            background:{GOLD};
        }}

        @media (max-width: 900px) {{
            .block-container {{ padding: .8rem 1rem 2rem; }}
            .adm-hero-inner {{ max-width:100%; }}
            .adm-hero-photo {{ display:none; }}
            .adm-insight:first-child {{ flex:1 1 100%; }}
        }}

        
       

        /* Preserve the custom sidebar content */
        [data-testid="stSidebar"] [data-testid="stSidebarContent"] {{
            padding-top: 0 !important;
            height: 100% !important;
        }}

        /* Hide Streamlit's default navigation only */
        [data-testid="stSidebarNav"] {{
            display: none !important;
        }}

        {ADMIN_LAYOUT_CSS}

        /* ---------- Colour accents: less plain white ---------- */
        .st-key-nd_main_nav {{ border-bottom: 2px solid {GOLD} !important; }}
        .adm-kpi {{
            background: linear-gradient(145deg, {PEARL} 40%, {MINT} 100%);
            border-top: 4px solid {FOREST};
        }}
        .adm-kpi:has(.adm-kpi-icon.gold) {{
            background: linear-gradient(145deg, {PEARL} 40%, {GOLD_SOFT} 100%);
            border-top-color: {GOLD};
        }}
        .adm-kpi-icon {{ background: {FOREST}; color: #fff; }}
        .adm-kpi-icon.gold {{ background: {GOLD}; color: {FOREST_DEEP}; }}
        div[class*="st-key-adm_card_"] {{ border-top: 4px solid {FOREST} !important; }}
        .adm-mini-table th {{ background: {MINT}; color: {FOREST}; }}
        .adm-insights {{ background: {MINT}; }}
        .adm-profile {{ border-color: {GOLD}; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# =========================================================
# GENERAL HELPERS
# =========================================================
PROJECT_ROOT = Path(__file__).resolve().parent.parent

SENSITIVE_KEY = re.compile(
    r"(pass(word)?|hash|token|secret|otp|salt|api[_-]?key|session)",
    re.IGNORECASE,
)
TIME_KEYS = (
    "created_at", "registered_at", "timestamp", "submitted_at",
    "predicted_at", "created", "date", "time", "datetime",
)


def esc(value):
    return html.escape(str(value))


def fmt_inr(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "—"
    if pd.isna(value):
        return "—"
    if value >= 10000000:
        return f"₹{value / 10000000:.2f} Cr"
    if value >= 100000:
        return f"₹{value / 100000:.2f} Lakh"
    return f"₹{value:,.0f}"


def fmt_dt(value, with_time=False):
    if value is None or pd.isna(value):
        return "Unknown"
    try:
        return value.strftime(
            "%d %b %Y, %H:%M UTC" if with_time else "%d %b %Y"
        )
    except Exception:
        return "Unknown"


def goto(section):
    st.session_state["admin_section"] = section
    st.rerun()


def card_title(title, subtitle=""):
    sub = f'<div class="adm-card-sub">{esc(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f'<div class="adm-card-title">{esc(title)}</div>{sub}',
        unsafe_allow_html=True,
    )


def empty_box(title, message):
    st.markdown(
        f"""
        <div class="adm-empty">
            <div style="font-size:26px">◌</div>
            <h4>{esc(title)}</h4>
            <div style="font-size:13px">{esc(message)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def note_box(message):
    st.markdown(f'<div class="adm-note">{esc(message)}</div>', unsafe_allow_html=True)


def kpi_card(icon, label, value, note, gold=False):
    st.markdown(
        f"""
        <div class="adm-kpi">
            <div class="adm-kpi-icon {'gold' if gold else ''}">{esc(icon)}</div>
            <div>
                <div class="adm-kpi-label">{esc(label)}</div>
                <div class="adm-kpi-value">{esc(value)}</div>
                <div class="adm-kpi-note">{esc(note)}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def to_csv_bytes(df):
    return df.to_csv(index=False).encode("utf-8-sig")


def find_col(df, names):
    if df is None or df.empty and len(df.columns) == 0:
        return None
    lookup = {str(c).lower().strip(): c for c in df.columns}
    for name in names:
        if name.lower() in lookup:
            return lookup[name.lower()]
    return None


# =========================================================
# DATABASE HELPERS
# =========================================================
def db_handle():
    return users_collection.database


def check_database():
    try:
        db_handle().client.admin.command("ping")
        return True, "MongoDB is responding."
    except Exception as exc:
        return False, str(exc)


def list_collection_names():
    try:
        return sorted(db_handle().list_collection_names())
    except Exception:
        return []


def resolve_collection(kind, candidates, names):
    """Pick the collection for an optional feature (admin can override)."""
    excluded = {"users", "admins", AUDIT_COLLECTION_NAME}
    choice = st.session_state.get(f"adm_src_{kind}", "Auto-detect")

    if choice == "None":
        return None
    if choice not in ("Auto-detect", "None") and choice in names:
        return choice

    lowered = {n.lower(): n for n in names if n not in excluded}
    for candidate in candidates:
        if candidate.lower() in lowered:
            return lowered[candidate.lower()]
    return None


def stringify(value):
    if isinstance(value, datetime):
        return value.strftime("%d %b %Y, %H:%M")
    if isinstance(value, (dict, list, tuple)):
        try:
            return json.dumps(value, default=str)[:300]
        except Exception:
            return str(value)[:300]
    return str(value)


def sanitize_doc(doc):
    return {
        str(k): stringify(v)
        for k, v in doc.items()
        if not SENSITIVE_KEY.search(str(k))
    }


def doc_time(doc):
    for key in TIME_KEYS:
        if doc.get(key) is not None:
            parsed = pd.to_datetime(doc[key], errors="coerce", utc=True)
            if not pd.isna(parsed):
                return parsed
    try:
        return pd.Timestamp(doc["_id"].generation_time).tz_convert("UTC")
    except Exception:
        return pd.NaT


def read_collection(name, limit=5000):
    """Return (DataFrame, total_count) for an optional collection."""
    collection = db_handle()[name]
    total = collection.count_documents({})
    rows = []
    for doc in collection.find({}).sort("_id", -1).limit(limit):
        row = sanitize_doc(doc)
        row["_time"] = doc_time(doc)
        rows.append(row)
    return pd.DataFrame(rows), total


def log_action(action, category, target=""):
    """Append a safe audit record. Never stores secrets."""
    try:
        db_handle()[AUDIT_COLLECTION_NAME].insert_one({
            "admin_name": str(admin_name),
            "admin_email": admin_email,
            "action": action,
            "category": category,
            "target": target,
            "timestamp": datetime.now(timezone.utc),
        })
        return True
    except Exception:
        return False


def get_audit_logs(limit=1000):
    try:
        docs = db_handle()[AUDIT_COLLECTION_NAME].find({}).sort(
            "timestamp", -1
        ).limit(limit)
        rows = []
        for doc in docs:
            stamp = pd.to_datetime(doc.get("timestamp"), errors="coerce", utc=True)
            rows.append({
                "Time": stamp,
                "Admin": doc.get("admin_name") or doc.get("admin_email") or "—",
                "Action": doc.get("action", ""),
                "Category": doc.get("category", ""),
                "Target": doc.get("target", ""),
            })
        return pd.DataFrame(rows, columns=[
            "Time", "Admin", "Action", "Category", "Target"
        ])
    except Exception:
        return None


# =========================================================
# ACCOUNTS
# =========================================================
ACCOUNT_PROJECTION = {
    "full_name": 1, "name": 1, "username": 1, "email": 1, "role": 1,
    "created_at": 1, "registered_at": 1,
    "status": 1, "is_active": 1, "active": 1,
}


def account_status(doc):
    if doc.get("status") is not None:
        return str(doc["status"]).title()
    for key in ("is_active", "active"):
        if doc.get(key) is not None:
            return "Active" if bool(doc[key]) else "Inactive"
    return None


def load_accounts(collection, role):
    """Return (DataFrame, {id: ObjectId}). Passwords are never fetched."""
    rows, oids = [], {}
    for doc in collection.find({}, ACCOUNT_PROJECTION):
        record_id = str(doc["_id"])
        oids[record_id] = doc["_id"]

        created = pd.NaT
        source = "Stored"
        for key in ("created_at", "registered_at"):
            if doc.get(key) is not None:
                created = pd.to_datetime(doc[key], errors="coerce", utc=True)
                if not pd.isna(created):
                    break
        if pd.isna(created):
            try:
                created = pd.Timestamp(
                    doc["_id"].generation_time
                ).tz_convert("UTC")
                source = "Estimated from record ID"
            except Exception:
                created = pd.NaT
                source = "Unknown"

        rows.append({
            "ID": record_id,
            "Name": doc.get("full_name") or doc.get("name") or "Unnamed",
            "Username": doc.get("username", ""),
            "Email": doc.get("email", ""),
            "Role": role,
            "Registered": created,
            "Date source": source,
            "Status": account_status(doc),
        })

    columns = [
        "ID", "Name", "Username", "Email", "Role",
        "Registered", "Date source", "Status",
    ]
    df = pd.DataFrame(rows, columns=columns)
    df["Registered"] = pd.to_datetime(df["Registered"], utc=True, errors="coerce")
    return df, oids


def is_current_admin(row):
    email = str(row.get("Email", "")).strip().lower()
    username = str(row.get("Username", "")).strip()
    return bool(
        (admin_email and email == admin_email)
        or (admin_username and username == admin_username)
    )


def monthly_counts(series, months=None):
    stamps = pd.to_datetime(series, utc=True, errors="coerce").dropna()
    if stamps.empty:
        return pd.DataFrame(columns=["Month", "Label", "Count"])

    periods = stamps.dt.tz_localize(None).dt.to_period("M")
    counts = periods.value_counts().sort_index()
    now_period = pd.Timestamp.now(tz="UTC").tz_localize(None).to_period("M")

    if months:
        index = pd.period_range(end=now_period, periods=int(months), freq="M")
    else:
        index = pd.period_range(
            start=counts.index.min(),
            end=max(counts.index.max(), now_period),
            freq="M",
        )

    counts = counts.reindex(index, fill_value=0)
    return pd.DataFrame({
        "Month": index.to_timestamp(),
        "Label": index.strftime("%b %Y"),
        "Count": counts.values.astype(int),
    })


# =========================================================
# DATASETS AND MODELS
# =========================================================
@st.cache_data(ttl=600, show_spinner=False)
def cached_dataset(kind):
    try:
        df, path, error = load_dataset(kind)
        return df, (str(path) if path else None), (str(error) if error else None)
    except Exception as exc:
        return None, None, str(exc)


DATASET_KINDS = (
    ("Used Cars", "used"),
    ("Electric Vehicles", "ev"),
    ("Maintenance Risk", "risk"),
)

VEHICLE_FIELDS = {
    "Car": ["car_name", "name", "model", "full_name", "car"],
    "Brand": ["brand", "make", "company", "manufacturer"],
    "Year": ["year", "model_year", "manufacturing_year", "manufacture_year"],
    "Fuel": ["fuel_type", "fuel"],
    "Transmission": ["transmission", "gear_type", "transmission_type"],
    "City": ["city", "location", "registered_city"],
    "KM Driven": ["km_driven", "kms_driven", "kilometers_driven", "km", "odometer"],
    "Owner": ["owner", "owner_type", "owners"],
    "Price": ["price", "selling_price", "listed_price"],
}

MULTI_WORD_BRANDS = (
    "maruti suzuki", "land rover", "mercedes benz", "mercedes-benz",
    "rolls royce", "aston martin", "alfa romeo", "force motors",
)


def derive_brand(name):
    text = str(name or "").strip()
    if not text:
        return None
    lowered = text.lower()
    for brand in MULTI_WORD_BRANDS:
        if lowered.startswith(brand):
            return text[:len(brand)].title()
    return text.split()[0].title()


def vehicle_view(df):
    """Standardise the used-car dataset for display.

    Returns (view_df, brand_is_derived). Only columns that exist are kept;
    nothing is invented.
    """
    if df is None or len(df) == 0:
        return pd.DataFrame(), False

    view = pd.DataFrame(index=df.index)
    for label, names in VEHICLE_FIELDS.items():
        column = find_col(df, names)
        if column is not None:
            view[label] = df[column]

    brand_derived = False
    if "Brand" not in view.columns and "Car" in view.columns:
        view.insert(1, "Brand", df[find_col(df, VEHICLE_FIELDS["Car"])].map(derive_brand))
        brand_derived = True

    if "Price" in view.columns:
        view["Price"] = pd.to_numeric(view["Price"], errors="coerce")
    for numeric in ("Year", "KM Driven"):
        if numeric in view.columns:
            view[numeric] = pd.to_numeric(view[numeric], errors="coerce")

    return view, brand_derived


def dataset_overview():
    rows = []
    for label, kind in DATASET_KINDS:
        df, path, error = cached_dataset(kind)
        loaded = df is not None
        cells = int(df.shape[0] * df.shape[1]) if loaded else 0
        missing = int(df.isna().sum().sum()) if loaded else 0
        rows.append({
            "Dataset": label,
            "Status": "Loaded" if loaded else "Unavailable",
            "Rows": len(df) if loaded else None,
            "Columns": df.shape[1] if loaded else None,
            "Missing %": round(missing / cells * 100, 2) if cells else None,
            "Source": path or "—",
            "Error": error or "",
        })
    return pd.DataFrame(rows)


def safe_model_status():
    try:
        return [(str(n), bool(f)) for n, f in (model_status() or [])], None
    except Exception as exc:
        return [], str(exc)


def model_artifact_files():
    folder = PROJECT_ROOT / "models"
    if not folder.is_dir():
        return pd.DataFrame()
    rows = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in (
            ".pkl", ".joblib", ".pickle", ".h5", ".keras", ".pt", ".onnx", ".json",
        ):
            stat = path.stat()
            rows.append({
                "File": path.name,
                "Size (KB)": round(stat.st_size / 1024, 1),
                "File modified": pd.Timestamp(
                    stat.st_mtime, unit="s", tz="UTC"
                ),
            })
    return pd.DataFrame(rows)


def load_price_metrics():
    """Return (metrics dict, source text). Values stay None if unverified."""
    metrics = {"MAE": None, "RMSE": None, "R2": None}

    for relative in (
        "models/price_model_metrics.json", "models/metrics.json",
        "models/model_metrics.json", "data/model_metrics.json",
    ):
        path = PROJECT_ROOT / relative
        if not path.is_file():
            continue
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(raw, dict):
            continue
        flat = {str(k).lower().replace("²", "2"): v for k, v in raw.items()}
        for target, keys in (
            ("MAE", ("mae",)),
            ("RMSE", ("rmse",)),
            ("R2", ("r2", "r2_score", "r_squared")),
        ):
            for key in keys:
                if isinstance(flat.get(key), (int, float)):
                    metrics[target] = float(flat[key])
                    break
        if any(v is not None for v in metrics.values()):
            return metrics, f"{relative}"

    if any(v is not None for v in PRICE_MODEL_METRICS_FALLBACK.values()):
        return dict(PRICE_MODEL_METRICS_FALLBACK), (
            "PRICE_MODEL_METRICS_FALLBACK in admin_dashboard.py"
        )
    return metrics, None


# =========================================================
# CHART HELPERS
# =========================================================
def style_chart(fig, height=300):
    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans, Arial, sans-serif", color=TEXT, size=12),
        margin=dict(l=8, r=8, t=28, b=8),
        legend=dict(
            orientation="h", yanchor="bottom", y=1.02,
            xanchor="left", x=0, bgcolor="rgba(0,0,0,0)",
        ),
        hoverlabel=dict(bgcolor="#fff", bordercolor=BORDER, font_color=TEXT),
    )
    fig.update_xaxes(gridcolor="#EDF1EC", linecolor=BORDER, zeroline=False)
    fig.update_yaxes(gridcolor="#EDF1EC", linecolor=BORDER, zeroline=False)
    return fig


def show_chart(fig, key, height=300, legend=None):
    style_chart(fig, height)
    if legend:
        fig.update_layout(legend=legend)
    # theme=None keeps these colours; Streamlit's chart theme would override
    # them (faint legend and axis text when Streamlit runs in dark mode).
    st.plotly_chart(
        fig, use_container_width=True, key=key, theme=None,
        config={"displayModeBar": False, "responsive": True},
    )


def counts_of(series, top=None):
    clean = series.dropna().astype(str).str.strip()
    clean = clean[clean != ""]
    counts = clean.value_counts()
    if top and len(counts) > top:
        counts = pd.concat([
            counts.head(top),
            pd.Series({"Others": int(counts.iloc[top:].sum())}),
        ])
    return counts


def donut_chart(counts, key, center_label="Records", height=270):
    if counts.empty:
        empty_box("No data", "This field is not available in the dataset.")
        return
    if not PLOTLY_AVAILABLE:
        st.dataframe(counts.rename("Records"), use_container_width=True)
        return
    fig = go.Figure(go.Pie(
        labels=list(counts.index), values=list(counts.values), hole=0.64,
        sort=False, marker=dict(colors=CHART_COLORS, line=dict(color="#fff", width=3)),
        textinfo="percent", textposition="inside", insidetextorientation="horizontal",
        hovertemplate="%{label}: %{value:,} (%{percent})<extra></extra>",
    ))
    fig.add_annotation(
        text=f"<b>{int(counts.sum()):,}</b><br><sup>{esc(center_label)}</sup>",
        x=0.5, y=0.5, showarrow=False, font=dict(size=18, color=FOREST),
    )
    # Small slices have no room for a label, so every share is also in the legend.
    total = max(float(counts.sum()), 1.0)
    fig.update_traces(labels=[
        f"{name}  {value / total * 100:.1f}%" for name, value in counts.items()
    ], hovertemplate="%{label}<br>%{value:,} records<extra></extra>")
    fig.update_layout(showlegend=True, uniformtext=dict(minsize=11, mode="hide"))
    show_chart(fig, key, height, legend=dict(
        orientation="h", yanchor="top", y=-0.04, xanchor="center", x=0.5,
    ))


def bar_chart(counts, key, horizontal=False, height=290, percent=False):
    if counts.empty:
        empty_box("No data", "This field is not available in the dataset.")
        return
    if not PLOTLY_AVAILABLE:
        st.bar_chart(counts)
        return

    total = max(int(counts.sum()), 1)
    labels = [
        f"{v / total * 100:.1f}%" if percent else f"{int(v):,}"
        for v in counts.values
    ]
    names = [str(n) for n in counts.index]

    if horizontal:
        fig = go.Figure(go.Bar(
            x=list(counts.values), y=names, text=labels,
            textposition="outside", orientation="h",
            marker=dict(color=FOREST),
        ))
        fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True)
        # Values are printed on the bars; leave room for the longest label.
        fig.update_xaxes(
            range=[0, max(float(counts.max()), 1.0) * 1.2],
            showticklabels=False, showgrid=False,
        )
    else:
        fig = go.Figure(go.Bar(
            x=names, y=list(counts.values), text=labels,
            textposition="outside", marker=dict(color=FOREST),
        ))
    fig.update_traces(cliponaxis=False)
    show_chart(fig, key, height)


def line_chart(frame, key, series, height=290):
    """frame: DataFrame with 'Label' plus the series columns."""
    if frame.empty:
        empty_box("No data", "There is no dated record to chart yet.")
        return
    if not PLOTLY_AVAILABLE:
        st.line_chart(frame.set_index("Label")[series])
        return
    fig = go.Figure()
    palette = [FOREST, GOLD, "#2E9C86"]
    for idx, name in enumerate(series):
        fig.add_trace(go.Scatter(
            x=frame["Label"], y=frame[name], name=name, mode="lines+markers",
            line=dict(color=palette[idx % 3], width=3),
            marker=dict(size=8, color="#fff", line=dict(color=palette[idx % 3], width=2)),
        ))
    fig.update_yaxes(rangemode="tozero")
    if frame[series].max().max() <= 5:
        fig.update_yaxes(dtick=1)  # counts are whole numbers
    show_chart(fig, key, height)


def histogram(values, key, label, height=290):
    values = pd.to_numeric(values, errors="coerce").dropna()
    if values.empty:
        empty_box("No data", f"No numeric {label.lower()} values were found.")
        return
    if not PLOTLY_AVAILABLE:
        st.bar_chart(values.round(-3).value_counts().sort_index())
        return
    fig = px.histogram(x=values, nbins=30, labels={"x": label},
                       color_discrete_sequence=[FOREST])
    fig.update_traces(marker_line_color="#fff", marker_line_width=0.8)
    fig.update_yaxes(title="Records")
    show_chart(fig, key, height)


# =========================================================
# TABLE HELPERS
# =========================================================
def paginate(df, key, default_size=25):
    total = len(df)
    c1, c2, c3 = st.columns([1, 1, 3])
    size = c1.selectbox(
        "Rows per page", PAGE_SIZE_OPTIONS,
        index=PAGE_SIZE_OPTIONS.index(default_size), key=f"{key}_size",
    )
    pages = max(1, -(-total // size))

    if pages > 1:
        page_key = f"{key}_page"
        if st.session_state.get(page_key, 1) > pages:
            st.session_state[page_key] = pages
        page = c2.number_input("Page", 1, pages, 1, key=page_key)
    else:
        page = 1
        c2.caption("Page 1 of 1")

    start = (int(page) - 1) * size
    end = min(start + size, total)
    c3.caption(f"Showing {start + 1 if total else 0}–{end} of {total:,} · page {int(page)} of {pages}")
    return df.iloc[start:end]


def selectable_table(df, key):
    """Show a table; return the index label of the selected row or None."""
    try:
        event = st.dataframe(
            df, hide_index=True, use_container_width=True,
            on_select="rerun", selection_mode="single-row", key=key,
        )
        rows = event.selection.rows
        return df.index[rows[0]] if rows else None
    except TypeError:
        st.dataframe(df, hide_index=True, use_container_width=True)
        number = st.number_input(
            "Row number to inspect on this page (0 = none)",
            0, max(len(df), 0), 0, key=f"{key}_fallback",
        )
        return df.index[int(number) - 1] if number else None


# =========================================================
# SMALL UI BUILDERS
# =========================================================
class RawHTML(str):
    """Marks a table cell as trusted, pre-escaped HTML."""


def mini_table(rows, headers):
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = ""
    for row in rows:
        cells = "".join(
            f"<td>{cell if isinstance(cell, RawHTML) else esc(cell)}</td>"
            for cell in row
        )
        body += f"<tr>{cells}</tr>"
    st.markdown(
        f'<table class="adm-mini-table"><tr>{head}</tr>{body}</table>',
        unsafe_allow_html=True,
    )


def status_pill(status):
    if status is None or str(status).strip() == "":
        return RawHTML('<span class="adm-pill gold">Not stored</span>')
    text = str(status)
    cls = "" if text.lower() in ("active", "approved", "resolved") else "gold"
    if text.lower() in ("inactive", "blocked", "disabled", "suspended"):
        cls = "red"
    return RawHTML(f'<span class="adm-pill {cls}">{esc(text)}</span>')


def card(name):
    return st.container(key=f"adm_card_{name}")


def inject_card_css():
    st.markdown(
        f"""
        <style>
        div[class*="st-key-adm_card_"] {{
            background:{PEARL}; border:1px solid {BORDER};
            border-radius:18px; padding:18px 20px;
            box-shadow: 0 6px 20px rgba(6,78,67,.05);
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def section_title(title, subtitle):
    st.markdown(
        f"""
        <div style="margin:2px 0 16px">
            <div style="font-size:30px;font-weight:800;color:{TEXT};
                        letter-spacing:-1px">{esc(title)}</div>
            <div class="adm-crumb">{esc(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=60, show_spinner=False)
def cached_collection(name):
    return read_collection(name)


# =========================================================
# PAGE BOOTSTRAP: NAVBAR, STYLES, LIVE DATA
# =========================================================
if top_nav is not None:
    try:
        top_nav(active="Admin")
    except Exception:
        pass  # the admin console still works without the shared navbar

inject_admin_css()
inject_card_css()

section = st.session_state.get("admin_section", "Overview")
if section not in SECTION_NAMES:
    section = "Overview"

db_ok, db_message = check_database()

users_df = None
admins_df = None
user_oids, admin_oids = {}, {}
accounts_error = None

if db_ok:
    try:
        users_df, user_oids = load_accounts(users_collection, "User")
        admins_df, admin_oids = load_accounts(admins_collection, "Admin")
    except Exception as exc:
        accounts_error = str(exc)
        users_df = admins_df = None

collection_names = list_collection_names() if db_ok else []
prediction_collection = resolve_collection(
    "predictions", PREDICTION_COLLECTION_CANDIDATES, collection_names
)
feedback_collection = resolve_collection(
    "feedback", FEEDBACK_COLLECTION_CANDIDATES, collection_names
)
listing_collection = resolve_collection(
    "listings", LISTING_COLLECTION_CANDIDATES, collection_names
)


def safe_collection(name):
    """(DataFrame, total) for an optional collection, or (None, 0)."""
    if not name:
        return None, 0
    try:
        return cached_collection(name)
    except Exception:
        return None, 0


# =========================================================
# SIDEBAR
# =========================================================
with st.sidebar:
    st.markdown(
        """
        <div class="adm-brand">
            <div class="adm-brand-mark">♛</div>
            <div>
                <div class="adm-brand-title">Admin Panel</div>
                <div class="adm-brand-sub">Manage · Monitor · Grow</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    for name, _icon, _title, _subtitle in SECTIONS:
        if st.button(
            name,
            icon=NAV_ICONS[name],
            key=f"adm_nav_{name}",
            type="primary" if name == section else "secondary",
            use_container_width=True,
        ):
            goto(name)

    dot = "#4ADE80" if db_ok else "#F87171"
    state_text = "Database connected" if db_ok else "Database offline"
    st.markdown(
        f"""
        <div class="adm-side-card">
            <div style="font-weight:800;font-size:13px">
                <span class="adm-dot" style="background:{dot}"></span>System Status
            </div>
            <div style="font-size:12px;color:#B8CCC5;margin-top:4px">{state_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    if st.button("Refresh data", icon=":material/refresh:", key="adm_refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    if st.button("View website", icon=":material/language:", key="adm_site", use_container_width=True):
        st.switch_page("app.py")

    if st.button("Sign out", icon=":material/logout:", key="adm_signout", use_container_width=True):
        for key in (
            "logged_in", "user", "username", "full_name", "email",
            "user_type", "role", "admin_logged_in", "admin",
            "admin_section",
        ):
            st.session_state.pop(key, None)
        st.switch_page("pages/login.py")

    # Keeps --adm-nav-bottom equal to the navbar's real bottom edge, which
    # changes with window width and zoom. Read-only: the navbar is not modified.
    components.html(
        """
        <script>
        const doc = window.parent.document;
        function syncNavBottom() {
            const nav = doc.querySelector(".st-key-nd_main_nav");
            if (!nav) return;
            const bottom = Math.ceil(nav.getBoundingClientRect().bottom);
            if (bottom > 0) {
                doc.documentElement.style.setProperty(
                    "--adm-nav-bottom", bottom + "px"
                );
            }
        }
        syncNavBottom();
        setInterval(syncNavBottom, 300);
        </script>
        """,
        height=0,
    )


# =========================================================
# TOP HEADER
# =========================================================
st.markdown(
    f"""
    <div class="adm-topbar">
        <div class="adm-crumb">Admin &nbsp;›&nbsp; <b style="color:{TEXT}">{esc(section)}</b></div>
        <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
            <span class="adm-crumb">Page loaded {datetime.now().strftime("%d %b %Y, %I:%M %p")}</span>
            <div class="adm-profile">
                <div class="adm-avatar">{admin_initial}</div>
                <div>
                    <div class="adm-profile-name">{safe_admin_name}</div>
                    <div class="adm-profile-role">Administrator</div>
                </div>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

if not db_ok:
    st.error(f"MongoDB is unavailable, so account data cannot be shown: {db_message}")
elif accounts_error:
    st.error(f"Unable to load account records: {accounts_error}")


# =========================================================
# OVERVIEW
# =========================================================
def render_overview():
    photo = hero_image_data_uri()
    photo_html = (
        f'<div class="adm-hero-photo" style="background-image:url(\'{photo}\')"></div>'
        if photo else ""
    )
    st.markdown(
        f"""
        <div class="adm-hero">
            {photo_html}
            <div class="adm-hero-inner">
                <div class="adm-welcome">Welcome back, {safe_admin_name}</div>
                <h1>AI-AutoInsight <span class="adm-accent">Admin</span> Dashboard</h1>
                <p>Monitor platform performance, manage users and gain
                insights from real data.</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    used_df, _path, used_error = cached_dataset("used")
    vdf, brand_derived = vehicle_view(used_df)
    statuses, _status_error = safe_model_status()
    found_models = sum(1 for _, ok in statuses if ok)

    now = pd.Timestamp.now(tz="UTC")
    new_this_month = None
    if users_df is not None and not users_df.empty:
        reg = users_df["Registered"]
        new_this_month = int(
            ((reg.dt.year == now.year) & (reg.dt.month == now.month)).sum()
        )

    pred_df, pred_total = safe_collection(prediction_collection)
    fb_df, fb_total = safe_collection(feedback_collection)

    cards = [
        ("☺", "Total Users",
         f"{len(users_df):,}" if users_df is not None else "—",
         f"{new_this_month} registered this month"
         if new_this_month is not None else "Database unavailable", False),
        ("♚", "Administrators",
         f"{len(admins_df):,}" if admins_df is not None else "—",
         "Admin accounts", True),
        ("▣", "Vehicle Records",
         f"{len(vdf):,}" if not vdf.empty else "—",
         "Used-car dataset" if not vdf.empty else "Dataset unavailable", False),
        ("✧", "AI Model Files",
         f"{found_models}/{len(statuses)}" if statuses else "—",
         "File availability only", True),
    ]
    if prediction_collection:
        cards.append(("◔", "Price Predictions", f"{pred_total:,}",
                      f"Collection: {prediction_collection}", False))
    if feedback_collection:
        cards.append(("✉", "Enquiries & Feedback", f"{fb_total:,}",
                      f"Collection: {feedback_collection}", True))

    for column, item in zip(st.columns(len(cards), gap="medium"), cards):
        with column:
            kpi_card(*item[:4], gold=item[4])

    st.write("")
    col_a, col_b, col_c = st.columns([1.5, 1.1, 1.1], gap="medium")

    with col_a:
        with card("trend"):
            card_title("Platform Analytics", "New registrations by month")
            choice = st.selectbox(
                "Period", ["Last 6 months", "Last 3 months", "Last 12 months"],
                key="adm_ov_period", label_visibility="collapsed",
            )
            months = int(re.search(r"\d+", choice).group())
            if users_df is None or users_df.empty:
                empty_box("No registrations", "No user records are available.")
            else:
                frame = monthly_counts(users_df["Registered"], months)
                frame = frame.rename(columns={"Count": "New users"})
                series = ["New users"]
                if pred_df is not None and not pred_df.empty:
                    pframe = monthly_counts(pred_df["_time"], months)
                    if len(pframe) == len(frame):
                        frame["Predictions"] = pframe["Count"].values
                        series.append("Predictions")
                line_chart(frame, "adm_ov_line", series)
                if (users_df["Date source"] != "Stored").any():
                    st.caption(
                        "Some accounts have no stored date; their record-creation "
                        "time is used instead."
                    )

    with col_b:
        with card("fuel"):
            card_title("Car Fuel Distribution", "Share of dataset records")
            if "Fuel" in vdf.columns:
                donut_chart(counts_of(vdf["Fuel"]), "adm_ov_fuel", height=346)
            else:
                empty_box("Not available", "No fuel column was found in the dataset.")

    with col_c:
        with card("brands"):
            card_title("Popular Brands", "Share of dataset records")
            if "Brand" in vdf.columns:
                bar_chart(counts_of(vdf["Brand"], top=5), "adm_ov_brands",
                          horizontal=True, height=346, percent=True)
                if brand_derived:
                    st.caption("Brand is taken from the first word of the car name.")
            else:
                empty_box("Not available", "No brand or car-name column was found.")

    st.write("")
    row3_a, row3_b, row3_c = st.columns([1.5, 1.2, 0.9], gap="medium")

    with row3_a:
        with card("recent_users"):
            card_title("Recent Users", "Newest registered accounts")
            if users_df is None or users_df.empty:
                empty_box("No users yet", "Registered users will appear here.")
            else:
                recent = users_df.sort_values("Registered", ascending=False, na_position="last").head(5)
                mini_table(
                    [
                        (r["Name"], r["Email"], fmt_dt(r["Registered"]), status_pill(r["Status"]))
                        for _, r in recent.iterrows()
                    ],
                    ["Name", "Email", "Joined On", "Status"],
                )
                if st.button("View all users →", key="adm_ov_all_users"):
                    goto("User Management")

    with row3_b:
        with card("model_perf"):
            card_title("Model Performance", "Price prediction model")
            metrics, source = load_price_metrics()
            if source is None:
                empty_box(
                    "No evaluation metrics recorded",
                    "Add verified MAE, RMSE and R² (see Settings) to show them here.",
                )
            else:
                r2 = metrics["R2"]
                if r2 is not None and PLOTLY_AVAILABLE:
                    r2_pct = r2 * 100 if r2 <= 1 else r2
                    fig = go.Figure(go.Pie(
                        values=[r2_pct, max(100 - r2_pct, 0)], hole=0.75,
                        sort=False, direction="clockwise", textinfo="none",
                        marker=dict(colors=[FOREST, "#E6EEE9"]), hoverinfo="skip",
                    ))
                    fig.add_annotation(
                        text=f"<b>{r2_pct:.1f}%</b><br><sup>R² Score</sup>",
                        x=0.5, y=0.5, showarrow=False, font=dict(size=20, color=FOREST),
                    )
                    fig.update_layout(showlegend=False)
                    show_chart(fig, "adm_ov_r2", 190)
                if metrics["MAE"] is not None:
                    st.markdown(f"**MAE:** {fmt_inr(metrics['MAE'])}")
                if metrics["RMSE"] is not None:
                    st.markdown(f"**RMSE:** {fmt_inr(metrics['RMSE'])}")
                st.caption(f"Source: {source}")
            if st.button("View details →", key="adm_ov_model_details"):
                goto("AI & Model Monitoring")

    with row3_c:
        with card("quick"):
            card_title("Quick Actions", "Jump to common tasks")
            for label, target in (
                ("▣  Manage Vehicles", "Vehicle Management"),
                ("☺  Manage Users", "User Management"),
                ("◔  View Analytics", "Platform Analytics"),
                ("✧  Check Model Status", "AI & Model Monitoring"),
                ("☰  View Activity Logs", "Activity Logs"),
            ):
                if st.button(label, key=f"adm_qa_{target}", use_container_width=True):
                    goto(target)

    st.write("")
    act_a, act_b = st.columns(2, gap="medium")

    with act_a:
        with card("recent_admin"):
            card_title("Recent Admin Actions", "From the audit log")
            logs = get_audit_logs(limit=5) if db_ok else None
            if logs is None or logs.empty:
                st.caption(
                    "No admin actions have been recorded yet. Deleting an account "
                    "or creating/removing an administrator is logged automatically."
                )
            else:
                mini_table(
                    [(fmt_dt(r["Time"], True), r["Admin"], r["Action"]) for _, r in logs.iterrows()],
                    ["Time", "Admin", "Action"],
                )

    with act_b:
        with card("recent_other"):
            card_title("Recent Predictions & Feedback", "From the detected collections")
            shown = False
            for label, frame in (("Predictions", pred_df), ("Feedback / enquiries", fb_df)):
                if frame is not None and not frame.empty:
                    shown = True
                    st.markdown(f"**{label}**")
                    cols = [c for c in frame.columns if c != "_time"][:4]
                    mini_table(
                        [tuple(r[c] for c in cols) for _, r in frame.head(3).iterrows()],
                        cols,
                    )
            if not shown:
                st.caption(
                    "No prediction-history or feedback collection was found, so "
                    "there is no activity to show. You can point the dashboard at "
                    "a collection in Settings."
                )

    # Key insights strip
    top_brand = top_fuel = None
    if "Brand" in vdf.columns:
        c = counts_of(vdf["Brand"])
        if not c.empty:
            top_brand = f"{c.index[0]} · {c.iloc[0] / c.sum() * 100:.1f}% of records"
    if "Fuel" in vdf.columns:
        c = counts_of(vdf["Fuel"])
        if not c.empty:
            top_fuel = f"{c.index[0]} · {c.iloc[0] / c.sum() * 100:.1f}% of records"

    insights = [
        ("Registrations", f"{new_this_month} new users this month" if new_this_month is not None else "Not available"),
        ("Most common brand", top_brand or "Not available"),
        ("Most common fuel type", top_fuel or "Not available"),
        ("Model files", f"{found_models} of {len(statuses)} found" if statuses else "Not available"),
    ]
    html_items = "".join(
        f"<div class='adm-insight'><b>{esc(t)}</b><span>{esc(v)}</span></div>"
        for t, v in insights
    )
    st.markdown(
        f"<div class='adm-insights'><div class='adm-insight'>Key Insights</div>{html_items}</div>",
        unsafe_allow_html=True,
    )

    summary = pd.DataFrame(
        [("Total users", len(users_df) if users_df is not None else "n/a"),
         ("Administrators", len(admins_df) if admins_df is not None else "n/a"),
         ("Vehicle records", len(vdf) if not vdf.empty else "n/a"),
         ("Model files found", f"{found_models}/{len(statuses)}" if statuses else "n/a"),
         ("Generated (UTC)", now.strftime("%Y-%m-%d %H:%M"))],
        columns=["Metric", "Value"],
    )
    st.write("")
    st.download_button(
        "⬇  Export overview report", data=to_csv_bytes(summary),
        file_name=f"ai_autoinsight_overview_{now.strftime('%Y%m%d')}.csv",
        mime="text/csv", type="primary", key="adm_ov_export",
    )


# =========================================================
# SHARED SECTION HELPERS
# =========================================================
def detail_table(mapping):
    rows = [{"Field": k, "Value": v} for k, v in mapping.items()]
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def sort_frame(frame, column, ascending):
    def key(series):
        if pd.api.types.is_string_dtype(series) or series.dtype == object:
            return series.astype(str).str.lower()
        return series

    return frame.sort_values(column, ascending=ascending, na_position="last", key=key)


def account_export(frame):
    out = frame[["Name", "Username", "Email", "Registered", "Date source", "Status"]].copy()
    out["Registered"] = out["Registered"].map(lambda v: fmt_dt(v, True))
    return out


def accounts_unavailable():
    empty_box(
        "Account data unavailable",
        "The database could not be reached, so accounts cannot be shown.",
    )


def require_typed_confirmation(label_value, key):
    token = label_value or "DELETE"
    typed = st.text_input(f"Type `{token}` to confirm", key=key)
    return typed.strip().lower() == token.lower()


# =========================================================
# USER MANAGEMENT
# =========================================================
def render_users():
    if users_df is None:
        accounts_unavailable()
        return
    if users_df.empty:
        empty_box("No registered users", "Users who register will appear here.")
        return

    now = pd.Timestamp.now(tz="UTC")
    reg = users_df["Registered"]
    this_month = int(((reg.dt.year == now.year) & (reg.dt.month == now.month)).sum())

    m1, m2, m3 = st.columns(3)
    m1.metric("Total users", f"{len(users_df):,}")
    m2.metric("Registered this month", f"{this_month:,}")
    m3.metric("With stored registration date", f"{int((users_df['Date source'] == 'Stored').sum()):,}")

    f1, f2, f3, f4 = st.columns([2, 1.6, 1, 1])
    search = f1.text_input("Search by name, username or email", key="adm_u_search")

    date_range = None
    dated = reg.dropna()
    if not dated.empty:
        dmin, dmax = dated.min().date(), dated.max().date()
        date_range = f2.date_input(
            "Registered between", (dmin, dmax), min_value=dmin, max_value=dmax,
        )
    sort_by = f3.selectbox("Sort by", ["Registered", "Name", "Email", "Username"], key="adm_u_sort")
    order = f4.selectbox("Order", ["Descending", "Ascending"], key="adm_u_order")

    frame = users_df
    term = search.strip().lower()
    if term:
        hay = frame[["Name", "Username", "Email"]].fillna("").astype(str).agg(" ".join, axis=1)
        frame = frame[hay.str.lower().str.contains(term, regex=False)]

    if isinstance(date_range, (tuple, list)) and len(date_range) == 2 and not dated.empty:
        start, end = date_range
        if (start, end) != (dmin, dmax):
            frame = frame[frame["Registered"].dt.date.between(start, end)]

    frame = sort_frame(frame, sort_by, order == "Ascending")

    if frame.empty:
        empty_box("No matching users", "Try a different search or date range.")
        return

    show_status = users_df["Status"].notna().any()
    page = paginate(frame, "adm_users")
    display = pd.DataFrame({
        "Name": page["Name"], "Username": page["Username"],
        "Email": page["Email"], "Registered": page["Registered"].map(fmt_dt),
    }, index=page.index)
    if show_status:
        display["Status"] = page["Status"].fillna("—")

    selected = selectable_table(display, "adm_users_table")
    if not show_status:
        st.caption(
            "Account status isn't stored on user records, so activate/deactivate "
            "controls are not shown."
        )

    st.download_button(
        "⬇  Export filtered users (CSV)", data=to_csv_bytes(account_export(frame)),
        file_name=f"ai_autoinsight_users_{now.strftime('%Y%m%d')}.csv",
        mime="text/csv", key="adm_u_export",
    )

    if selected is None:
        st.caption("Select a row to view details.")
        return

    row = users_df.loc[selected]
    with card("user_detail"):
        card_title(f"User details — {row['Name']}")
        info = {
            "Name": row["Name"], "Username": row["Username"] or "—",
            "Email": row["Email"] or "—", "Role": row["Role"],
            "Registered": fmt_dt(row["Registered"], True),
            "Registration date source": row["Date source"],
            "Status": row["Status"] or "Not stored",
        }
        try:
            doc = users_collection.find_one({"_id": user_oids[row["ID"]]}) or {}
            for key, value in sanitize_doc(doc).items():
                if key not in ("_id",) and key not in info and key.lower() not in (
                    "full_name", "name", "username", "email", "role",
                    "created_at", "registered_at",
                ):
                    info[key] = value
        except Exception:
            pass
        detail_table(info)

        with st.expander("Delete this account"):
            st.warning(
                "Deleting an account is permanent. Records stored elsewhere "
                "(for example saved cars or prediction history) are not deleted."
            )
            confirmed = require_typed_confirmation(row["Email"], f"adm_u_del_{row['ID']}")
            if st.button("Permanently delete account", type="primary",
                         disabled=not confirmed, key=f"adm_u_delbtn_{row['ID']}"):
                try:
                    result = users_collection.delete_one({"_id": user_oids[row["ID"]]})
                    if result.deleted_count:
                        log_action("Deleted user account", "User deletion",
                                   f"{row['Name']} <{row['Email']}>")
                        st.cache_data.clear()
                        st.session_state["adm_flash"] = ("success", "Account deleted.")
                        st.rerun()
                    else:
                        st.error("That account was not found. It may already be deleted.")
                except Exception as exc:
                    st.error(f"Deletion failed: {exc}")


# =========================================================
# ADMIN MANAGEMENT
# =========================================================
def render_admins():
    if admins_df is None:
        accounts_unavailable()
        return

    identifiable = bool(admin_email or admin_username)
    table = pd.DataFrame({
        "Name": admins_df["Name"], "Username": admins_df["Username"],
        "Email": admins_df["Email"],
        "Created": admins_df["Registered"].map(fmt_dt),
        "Status": admins_df["Status"].fillna("—"),
        "Account": admins_df.apply(lambda r: "You" if is_current_admin(r) else "", axis=1),
    })

    with card("admins_list"):
        card_title("Administrator accounts", f"{len(admins_df)} administrator(s)")
        st.dataframe(table, hide_index=True, use_container_width=True)
        if (admins_df["Date source"] != "Stored").any():
            st.caption(
                "Administrators without a stored creation date show the time "
                "their record was created in the database."
            )

    st.write("")
    with st.expander("＋ Create administrator account"):
        st.warning("Only create administrator accounts for trusted team members.")
        with st.form("adm_create_admin", clear_on_submit=True):
            new_name = st.text_input("Full name")
            new_email = st.text_input("Email address")
            new_password = st.text_input("Password", type="password")
            confirm_password = st.text_input("Confirm password", type="password")
            submitted = st.form_submit_button(
                "Create administrator", type="primary", use_container_width=True
            )

        if submitted:
            name = new_name.strip()
            email = new_email.strip().lower()
            username = email.split("@")[0] if "@" in email else ""

            if not all([name, email, new_password, confirm_password]):
                st.warning("Complete all fields.")
            elif not re.fullmatch(EMAIL_REGEX, email):
                st.error("Enter a valid email address.")
            elif len(new_password) < 6:
                st.error("Password must be at least 6 characters.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                duplicate = {"$or": [{"email": email}, {"username": username}]}
                try:
                    if users_collection.find_one(duplicate) or admins_collection.find_one(duplicate):
                        st.error("That email or username already exists.")
                    else:
                        admins_collection.insert_one({
                            "full_name": name,
                            "username": username,
                            "email": email,
                            "password": hash_password(new_password),
                            "role": "admin",
                            "created_at": datetime.now(timezone.utc),
                        })
                        log_action("Created administrator", "Admin management", f"{name} <{email}>")
                        st.cache_data.clear()
                        st.session_state["adm_flash"] = ("success", "Administrator created successfully.")
                        st.rerun()
                except Exception as exc:
                    st.error(f"Could not create administrator: {exc}")

    with st.expander("Remove an administrator"):
        if not identifiable:
            st.warning(
                "Your own admin account can't be identified from the current "
                "session, so removal is disabled to avoid locking you out."
            )
            return
        if len(admins_df) <= 1:
            st.warning("The only administrator account cannot be removed.")
            return

        others = admins_df[~admins_df.apply(is_current_admin, axis=1)]
        if others.empty:
            st.info("There are no other administrators to remove.")
            return

        labels = {
            f"{r['Name']} · {r['Email'] or r['Username']}": r
            for _, r in others.iterrows()
        }
        pick = st.selectbox("Administrator to remove", list(labels), key="adm_a_pick")
        chosen = labels.get(pick)
        if chosen is None:
            chosen = next(iter(labels.values()))
        st.error("Removing an administrator is permanent. You cannot remove your own account.")
        confirmed = require_typed_confirmation(chosen["Email"], f"adm_a_del_{chosen['ID']}")

        if st.button("Permanently remove administrator", type="primary",
                     disabled=not confirmed, key=f"adm_a_delbtn_{chosen['ID']}"):
            try:
                result = admins_collection.delete_one({"_id": admin_oids[chosen["ID"]]})
                if result.deleted_count:
                    log_action("Removed administrator", "Admin management",
                               f"{chosen['Name']} <{chosen['Email']}>")
                    st.cache_data.clear()
                    st.session_state["adm_flash"] = ("success", "Administrator removed.")
                    st.rerun()
                else:
                    st.error("That administrator was not found.")
            except Exception as exc:
                st.error(f"Removal failed: {exc}")


# =========================================================
# VEHICLE MANAGEMENT
# =========================================================
def distribution_grid(frame, prefix):
    left, right = st.columns(2, gap="medium")
    with left:
        with card(f"{prefix}_brand"):
            card_title("Top brands")
            if "Brand" in frame.columns:
                bar_chart(counts_of(frame["Brand"], top=10), f"{prefix}_brand_chart", horizontal=True)
            else:
                st.caption("No brand data.")
    with right:
        with card(f"{prefix}_city"):
            card_title("Top cities")
            if "City" in frame.columns:
                bar_chart(counts_of(frame["City"], top=10), f"{prefix}_city_chart", horizontal=True)
            else:
                st.caption("No city column in this dataset.")
    st.write("")
    left, right = st.columns(2, gap="medium")
    with left:
        with card(f"{prefix}_fuel"):
            card_title("Fuel type")
            if "Fuel" in frame.columns:
                donut_chart(counts_of(frame["Fuel"]), f"{prefix}_fuel_chart")
            else:
                st.caption("No fuel column in this dataset.")
    with right:
        with card(f"{prefix}_trans"):
            card_title("Transmission")
            if "Transmission" in frame.columns:
                donut_chart(counts_of(frame["Transmission"]), f"{prefix}_trans_chart")
            else:
                st.caption("No transmission column in this dataset.")


def render_vehicles():
    used_df, _path, error = cached_dataset("used")
    vdf, brand_derived = vehicle_view(used_df)

    if vdf.empty:
        empty_box("Vehicle dataset unavailable", error or "The used-car dataset returned no records.")
        return

    note = (
        "These are dataset vehicle records used for analysis and price "
        "prediction. They are not live seller listings, so they are shown "
        "read-only."
    )
    if listing_collection:
        note += f" User-submitted listings were found in '{listing_collection}' and appear in their own tab."
    note_box(note)

    frame = vdf
    c1, c2, c3, c4 = st.columns([2, 1.2, 1.2, 1.2])
    search = c1.text_input("Search by car name or brand", key="adm_v_search")
    term = search.strip().lower()
    if term:
        hay = pd.Series("", index=frame.index)
        for col in ("Car", "Brand"):
            if col in frame.columns:
                hay = hay + " " + frame[col].fillna("").astype(str)
        frame = frame[hay.str.lower().str.contains(term, regex=False)]

    for label, col, widget in (
        ("City", "City", c2), ("Fuel type", "Fuel", c3), ("Transmission", "Transmission", c4),
    ):
        if col in vdf.columns:
            options = sorted(vdf[col].dropna().astype(str).unique())
            key = f"adm_v_{col}"
            st.session_state[key] = [v for v in st.session_state.get(key, []) if v in options]
            picked = widget.multiselect(label, options, key=key)
            if picked:
                frame = frame[frame[col].astype(str).isin(picked)]

    if "Price" in vdf.columns and vdf["Price"].notna().any():
        pmin, pmax = float(vdf["Price"].min()), float(vdf["Price"].max())
        if pmin < pmax:
            lo, hi = st.slider(
                "Price range", pmin, pmax, (pmin, pmax),
                step=max(1.0, float(round((pmax - pmin) / 200))), format="%.0f",
            )
            if (lo, hi) != (pmin, pmax):
                frame = frame[frame["Price"].between(lo, hi)]
                st.caption(f"Price filter: {fmt_inr(lo)} – {fmt_inr(hi)}")

    s1, s2 = st.columns([1, 1])
    sortable = [c for c in ("Price", "Brand", "City", "Year", "Car", "KM Driven") if c in frame.columns]
    sort_by = s1.selectbox("Sort by", sortable, key="adm_v_sort") if sortable else None
    order = s2.selectbox("Order", ["Descending", "Ascending"], key="adm_v_order")
    if sort_by:
        frame = sort_frame(frame, sort_by, order == "Ascending")

    tab_names = ["Records", "Distribution"] + (["Submitted listings"] if listing_collection else [])
    tabs = st.tabs(tab_names)

    with tabs[0]:
        m1, m2, m3 = st.columns(3)
        m1.metric("Matching records", f"{len(frame):,}", f"of {len(vdf):,}", delta_color="off")
        if "Price" in frame.columns and frame["Price"].notna().any():
            m2.metric("Average price", fmt_inr(frame["Price"].mean()))
            m3.metric("Median price", fmt_inr(frame["Price"].median()))

        if frame.empty:
            empty_box("No matching vehicles", "Try widening the filters.")
        else:
            if brand_derived:
                st.caption("Brand is taken from the first word of the car name.")
            page = paginate(frame, "adm_vehicles")
            display = page.copy()
            if "Price" in display.columns:
                display["Price"] = display["Price"].map(fmt_inr)
            for col in ("Year", "KM Driven"):
                if col in display.columns:
                    display[col] = display[col].map(lambda v: "—" if pd.isna(v) else f"{int(v):,}" if col == "KM Driven" else f"{int(v)}")
            selected = selectable_table(display, "adm_vehicles_table")

            st.download_button(
                "⬇  Export filtered vehicles (CSV)", data=to_csv_bytes(frame),
                file_name=f"ai_autoinsight_vehicles_{pd.Timestamp.now().strftime('%Y%m%d')}.csv",
                mime="text/csv", key="adm_v_export",
            )

            if selected is not None:
                with card("vehicle_detail"):
                    card_title("Vehicle details")
                    raw = used_df.loc[selected].dropna()
                    detail_table(sanitize_doc(raw.to_dict()))
            else:
                st.caption("Select a row to view all stored fields.")

    with tabs[1]:
        if frame.empty:
            empty_box("No data", "No vehicles match the current filters.")
        else:
            distribution_grid(frame, "adm_vd")

    if listing_collection:
        with tabs[2]:
            ldf, total = safe_collection(listing_collection)
            if ldf is None or ldf.empty:
                empty_box("No submitted listings", f"The '{listing_collection}' collection is empty.")
            else:
                shown = ldf.drop(columns=["_time"], errors="ignore")
                term = st.text_input("Search listings", key="adm_l_search").strip().lower()
                if term:
                    hay = shown.astype(str).agg(" ".join, axis=1).str.lower()
                    shown = shown[hay.str.contains(term, regex=False)]
                st.caption(f"{len(shown):,} of {total:,} records")
                st.dataframe(shown, hide_index=True, use_container_width=True)
                st.download_button("⬇  Export listings (CSV)", data=to_csv_bytes(shown),
                                   file_name="ai_autoinsight_listings.csv", mime="text/csv",
                                   key="adm_l_export")


# =========================================================
# PLATFORM ANALYTICS
# =========================================================
def combined_monthly(series_map, months):
    frames = {}
    for name, series in series_map.items():
        if series is not None and pd.to_datetime(series, utc=True, errors="coerce").notna().any():
            frames[name] = monthly_counts(series, months).set_index("Month")["Count"]
    if not frames:
        return pd.DataFrame()
    merged = pd.DataFrame(frames).fillna(0).astype(int).sort_index()
    merged.insert(0, "Label", merged.index.strftime("%b %Y"))
    return merged.reset_index(drop=True)


def render_analytics():
    pred_df, _ = safe_collection(prediction_collection)

    st.markdown("#### Registrations")
    period = st.selectbox("Period", ["Last 6 months", "Last 12 months", "All time"], key="adm_an_period")
    months = {"Last 6 months": 6, "Last 12 months": 12, "All time": None}[period]

    left, right = st.columns([2, 1], gap="medium")
    with left:
        with card("an_reg"):
            card_title("Account registrations", "New accounts per month")
            if users_df is None:
                accounts_unavailable()
            else:
                frame = combined_monthly({
                    "Users": users_df["Registered"],
                    "Administrators": admins_df["Registered"] if admins_df is not None else None,
                }, months)
                if frame.empty:
                    empty_box("No dated records", "No registration dates are available.")
                else:
                    line_chart(frame, "adm_an_reg_line", [c for c in frame.columns if c != "Label"])
                    st.caption(
                        "Uses the stored registration date; where none exists, the "
                        "time the record was created in MongoDB."
                    )
    with right:
        with card("an_roles"):
            card_title("Accounts by role")
            if users_df is None or admins_df is None:
                accounts_unavailable()
            else:
                donut_chart(
                    pd.Series({"Users": len(users_df), "Administrators": len(admins_df)}),
                    "adm_an_roles", "Accounts",
                )

    if pred_df is not None and not pred_df.empty:
        st.write("")
        with card("an_pred"):
            card_title("AI prediction activity", f"From the '{prediction_collection}' collection")
            frame = combined_monthly({"Predictions": pred_df["_time"]}, months)
            line_chart(frame, "adm_an_pred_line", ["Predictions"]) if not frame.empty else st.caption("No dated prediction records.")
    else:
        st.caption("Prediction activity is not shown because no prediction-history collection was found.")

    st.markdown("#### Vehicle data")
    used_df, _path, error = cached_dataset("used")
    vdf, brand_derived = vehicle_view(used_df)
    if vdf.empty:
        empty_box("Vehicle dataset unavailable", error or "No records were loaded.")
        return

    frame = vdf
    fcols = st.columns(2)
    for widget, label, col in ((fcols[0], "Filter by fuel type", "Fuel"), (fcols[1], "Filter by city", "City")):
        if col in vdf.columns:
            options = sorted(vdf[col].dropna().astype(str).unique())
            key = f"adm_an_{col}"
            st.session_state[key] = [v for v in st.session_state.get(key, []) if v in options]
            picked = widget.multiselect(label, options, key=key)
            if picked:
                frame = frame[frame[col].astype(str).isin(picked)]

    if frame.empty:
        empty_box("No data", "No vehicles match these filters.")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Vehicles", f"{len(frame):,}")
    if "Price" in frame.columns and frame["Price"].notna().any():
        m2.metric("Average price", fmt_inr(frame["Price"].mean()))
        m3.metric("Median price", fmt_inr(frame["Price"].median()))
    if "Brand" in frame.columns:
        m4.metric("Brands", f"{frame['Brand'].nunique():,}")
    if brand_derived:
        st.caption("Brand is taken from the first word of the car name.")

    distribution_grid(frame, "adm_an")
    st.write("")
    left, right = st.columns(2, gap="medium")
    with left:
        with card("an_price"):
            card_title("Price distribution")
            if "Price" in frame.columns:
                histogram(frame["Price"], "adm_an_price_hist", "Price (₹)")
            else:
                st.caption("No price column in this dataset.")
    with right:
        with card("an_age"):
            card_title("Vehicle age", "Years since model year")
            if "Year" in frame.columns:
                age = datetime.now().year - frame["Year"]
                histogram(age[(age >= 0) & (age <= 40)], "adm_an_age_hist", "Age (years)")
            else:
                st.caption("No model-year column in this dataset.")


# =========================================================
# AI & MODEL MONITORING
# =========================================================
def render_models():
    statuses, status_error = safe_model_status()
    datasets = dataset_overview()
    files = model_artifact_files()
    metrics, source = load_price_metrics()
    pred_df, pred_total = safe_collection(prediction_collection)

    found = sum(1 for _, ok in statuses if ok)
    loaded = int((datasets["Status"] == "Loaded").sum())

    cards = [
        ("✧", "Model files found", f"{found}/{len(statuses)}" if statuses else "—", "File availability only", False),
        ("▤", "Datasets loaded", f"{loaded}/{len(datasets)}", "Used cars, EV, maintenance risk", True),
        ("◔", "Evaluation metrics", "Recorded" if source else "Not recorded",
         source or "No verified metrics found", False),
        ("☰", "Prediction records", f"{pred_total:,}" if prediction_collection else "Not tracked",
         f"Collection: {prediction_collection}" if prediction_collection else "No history collection found", True),
    ]
    for column, item in zip(st.columns(4, gap="medium"), cards):
        with column:
            kpi_card(*item[:4], gold=item[4])

    problems = []
    if status_error:
        problems.append(f"Model status could not be read: {status_error}")
    problems += [f"Model file missing: {n}" for n, ok in statuses if not ok]
    for _, r in datasets.iterrows():
        if r["Status"] != "Loaded":
            problems.append(f"{r['Dataset']} dataset unavailable" + (f": {r['Error']}" if r["Error"] else ""))
    st.write("")
    if problems:
        for text in problems:
            st.warning(text)
    else:
        st.success("All configured model files were found and all datasets loaded.")
    st.caption(
        "A model file being present does not prove it is accurate or up to date. "
        "Models are never retrained from this dashboard."
    )

    left, right = st.columns(2, gap="medium")
    with left:
        with card("mdl_status"):
            card_title("Model availability", "Reported by the project's model_status()")
            if statuses:
                mini_table(
                    [(n, RawHTML(f'<span class="adm-pill {"" if ok else "red"}">{"File found" if ok else "File missing"}</span>'))
                     for n, ok in statuses],
                    ["Model", "Status"],
                )
            else:
                st.caption("No model entries were returned.")
    with right:
        with card("mdl_metrics"):
            card_title("Price model evaluation", "Recorded results, not live measurements")
            if source is None:
                st.caption(
                    "No verified metrics were found. To show MAE, RMSE and R², "
                    "save your real evaluation results as models/price_model_metrics.json, "
                    'for example {"MAE": 0, "RMSE": 0, "R2": 0} using your own numbers, '
                    "or fill PRICE_MODEL_METRICS_FALLBACK at the top of this file."
                )
            else:
                a, b, c = st.columns(3)
                a.metric("MAE", fmt_inr(metrics["MAE"]) if metrics["MAE"] is not None else "—")
                b.metric("RMSE", fmt_inr(metrics["RMSE"]) if metrics["RMSE"] is not None else "—")
                if metrics["R2"] is not None:
                    r2 = metrics["R2"]
                    c.metric("R² score", f"{(r2 * 100 if r2 <= 1 else r2):.1f}%")
                else:
                    c.metric("R² score", "—")
                st.caption(f"Source: {source}")

    st.write("")
    with card("mdl_files"):
        card_title("Model artifact files", "Read from the project's models folder")
        if files.empty:
            st.caption("No model files were found in the models folder.")
        else:
            shown = files.copy()
            shown["File modified"] = shown["File modified"].map(lambda v: fmt_dt(v, True))
            st.dataframe(shown, hide_index=True, use_container_width=True)
            st.caption("'File modified' is the file-system timestamp, not a training record.")

    st.write("")
    with card("mdl_datasets"):
        card_title("Dataset availability")
        shown = datasets.copy()
        shown["Missing %"] = shown["Missing %"].map(lambda v: "—" if pd.isna(v) else f"{v}%")
        st.dataframe(shown.drop(columns=["Error"]), hide_index=True, use_container_width=True)

    if pred_df is not None and not pred_df.empty:
        st.write("")
        with card("mdl_pred"):
            card_title("Prediction activity", f"From the '{prediction_collection}' collection")
            frame = combined_monthly({"Predictions": pred_df["_time"]}, 12)
            if not frame.empty:
                line_chart(frame, "adm_md_pred_line", ["Predictions"])
            st.dataframe(
                pred_df.drop(columns=["_time"], errors="ignore").head(20),
                hide_index=True, use_container_width=True,
            )


# =========================================================
# ENQUIRIES & FEEDBACK
# =========================================================
def render_feedback():
    if not feedback_collection:
        empty_box(
            "No enquiries or feedback collection found",
            "Nothing is stored to review yet. Once your app saves messages to a "
            "MongoDB collection, it will appear here.",
        )
        with st.expander("What the dashboard looks for"):
            st.write(
                "Collections named: " + ", ".join(FEEDBACK_COLLECTION_CANDIDATES) + ". "
                "Suggested fields: name, email, message, created_at and optionally "
                "status. If your collection has a different name, choose it in "
                "Settings → Data sources."
            )
        return

    df, total = safe_collection(feedback_collection)
    if df is None or df.empty:
        empty_box("Nothing to review", f"The '{feedback_collection}' collection is empty.")
        return

    shown = df.copy()
    term = st.text_input("Search enquiries and feedback", key="adm_f_search").strip().lower()
    if term:
        text_cols = [c for c in shown.columns if c != "_time"]
        hay = shown[text_cols].astype(str).agg(" ".join, axis=1).str.lower()
        shown = shown[hay.str.contains(term, regex=False)]

    status_col = next((c for c in shown.columns if c.lower() == "status"), None)
    if status_col:
        options = ["All"] + sorted(df[status_col].dropna().astype(str).unique())
        pick = st.selectbox("Status", options, key="adm_f_status")
        if pick != "All":
            shown = shown[shown[status_col].astype(str) == pick]

    m1, m2 = st.columns(2)
    m1.metric("Total records", f"{total:,}")
    m2.metric("Matching", f"{len(shown):,}")
    st.caption(f"Reading from '{feedback_collection}' (newest {len(df):,} records). This view is read-only.")

    if shown.empty:
        empty_box("No matching records", "Try a different search.")
        return

    page = paginate(shown, "adm_feedback")
    display = page.copy()
    display["Received"] = display["_time"].map(fmt_dt)
    display = display.drop(columns=["_time"])
    selected = selectable_table(display, "adm_feedback_table")

    export = shown.copy()
    export["_time"] = export["_time"].map(lambda v: fmt_dt(v, True))
    st.download_button("⬇  Export (CSV)", data=to_csv_bytes(export.rename(columns={"_time": "Received"})),
                       file_name="ai_autoinsight_feedback.csv", mime="text/csv", key="adm_f_export")

    if selected is not None:
        with card("feedback_detail"):
            card_title("Record details")
            detail_table({k: v for k, v in display.loc[selected].items() if pd.notna(v)})


# =========================================================
# REPORTS
# =========================================================
def build_analytics_report(vdf):
    rows = []
    if users_df is not None:
        rows.append(("Accounts", "Total users", len(users_df)))
        for _, r in monthly_counts(users_df["Registered"]).iterrows():
            rows.append(("New users by month", r["Label"], r["Count"]))
    if admins_df is not None:
        rows.append(("Accounts", "Administrators", len(admins_df)))
    if not vdf.empty:
        rows.append(("Vehicles", "Records", len(vdf)))
        if "Price" in vdf.columns and vdf["Price"].notna().any():
            rows.append(("Vehicles", "Average price", round(float(vdf["Price"].mean()), 2)))
            rows.append(("Vehicles", "Median price", round(float(vdf["Price"].median()), 2)))
        for label, col in (("Fuel type", "Fuel"), ("Transmission", "Transmission"),
                           ("Brand (top 15)", "Brand"), ("City (top 15)", "City")):
            if col in vdf.columns:
                for name, count in counts_of(vdf[col]).head(15).items():
                    rows.append((label, name, int(count)))
    return pd.DataFrame(rows, columns=["Section", "Item", "Value"]) if rows else None


def build_model_report():
    statuses, _ = safe_model_status()
    metrics, source = load_price_metrics()
    rows = [("Model file", n, "Found" if ok else "Missing") for n, ok in statuses]
    for _, r in dataset_overview().iterrows():
        rows.append(("Dataset", r["Dataset"], f"{r['Status']} · rows={r['Rows']} · columns={r['Columns']}"))
    if source:
        for k, v in metrics.items():
            if v is not None:
                rows.append(("Evaluation metric", k, v))
        rows.append(("Metric source", source, ""))
    return pd.DataFrame(rows, columns=["Type", "Item", "Detail"]) if rows else None


def report_row(title, description, frame, filename, key):
    c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
    with c1:
        st.markdown(f"**{title}**")
        st.caption(description)
    with c2:
        if frame is None or len(frame) == 0:
            st.caption("Not available")
        else:
            st.download_button(
                f"⬇  CSV · {len(frame):,} rows", data=to_csv_bytes(frame),
                file_name=filename, mime="text/csv", type="primary",
                use_container_width=True, key=key,
            )
    st.divider()


def render_reports():
    stamp = pd.Timestamp.now().strftime("%Y%m%d")
    used_df, _p, _e = cached_dataset("used")
    vdf, _ = vehicle_view(used_df)
    fb_df, _ = safe_collection(feedback_collection)
    logs = get_audit_logs() if db_ok else None

    with card("reports"):
        report_row(
            "User report", "Registered users: name, username, email, registration date and status. No passwords.",
            account_export(users_df) if users_df is not None and not users_df.empty else None,
            f"ai_autoinsight_users_{stamp}.csv", "adm_r_users")
        report_row(
            "Administrator report", "Administrator accounts and creation dates.",
            account_export(admins_df) if admins_df is not None and not admins_df.empty else None,
            f"ai_autoinsight_admins_{stamp}.csv", "adm_r_admins")
        report_row(
            "Vehicle dataset report", "Complete used-car dataset with every original column.",
            used_df if used_df is not None and len(used_df) else None,
            f"ai_autoinsight_vehicles_{stamp}.csv", "adm_r_vehicles")
        report_row(
            "Platform analytics report", "Registration trend and vehicle distribution summary.",
            build_analytics_report(vdf), f"ai_autoinsight_analytics_{stamp}.csv", "adm_r_analytics")
        report_row(
            "AI model report", "Model file status, dataset availability and recorded evaluation metrics.",
            build_model_report(), f"ai_autoinsight_models_{stamp}.csv", "adm_r_models")
        report_row(
            "Enquiries & feedback report",
            "Records from the detected feedback collection." if feedback_collection
            else "Unavailable: no enquiry or feedback collection was found.",
            (fb_df.assign(_time=fb_df["_time"].map(lambda v: fmt_dt(v, True))).rename(columns={"_time": "Received"})
             if fb_df is not None and not fb_df.empty else None),
            f"ai_autoinsight_feedback_{stamp}.csv", "adm_r_feedback")
        report_row(
            "Admin activity report", "Audit trail of administrative actions.",
            logs.assign(Time=logs["Time"].map(lambda v: fmt_dt(v, True))) if logs is not None and not logs.empty else None,
            f"ai_autoinsight_activity_{stamp}.csv", "adm_r_activity")


# =========================================================
# SETTINGS
# =========================================================
def render_settings():
    left, right = st.columns(2, gap="medium")

    with left:
        with card("set_profile"):
            card_title("Admin profile", "From your current session")
            detail_table({
                "Name": str(admin_name),
                "Username": admin_username or "—",
                "Email": admin_email or "—",
                "Role": "Administrator",
            })

    with right:
        with card("set_platform"):
            card_title("Platform information")
            datasets = dataset_overview()
            info = {
                "Database": "Connected" if db_ok else f"Offline ({db_message})",
                "Collections found": len(collection_names),
                "Audit log collection": AUDIT_COLLECTION_NAME,
                "Streamlit": st.__version__,
                "Pandas": pd.__version__,
                "Plotly": "Available" if PLOTLY_AVAILABLE else "Not installed",
                "Datasets loaded": f"{int((datasets['Status'] == 'Loaded').sum())}/{len(datasets)}",
            }
            detail_table(info)

    st.write("")
    with card("set_sources"):
        card_title(
            "Data sources",
            "Choose which MongoDB collections hold optional data. Leave on Auto-detect "
            "unless the wrong one is picked.",
        )
        options_base = [n for n in collection_names if n not in ("users", "admins", AUDIT_COLLECTION_NAME)]
        options = ["Auto-detect", "None"] + options_base
        changed = False
        for kind, label, active in (
            ("predictions", "Prediction history", prediction_collection),
            ("feedback", "Enquiries & feedback", feedback_collection),
            ("listings", "User-submitted listings", listing_collection),
        ):
            saved = st.session_state.get(f"adm_src_{kind}", "Auto-detect")
            choice = st.selectbox(
                label, options,
                index=options.index(saved) if saved in options else 0,
                key=f"adm_set_{kind}",
                help=f"Currently using: {active or 'nothing found'}",
            )
            st.caption(f"Currently using: {active or 'nothing found'}")
            if choice != saved:
                st.session_state[f"adm_src_{kind}"] = choice
                changed = True
        if changed:
            st.rerun()

    st.write("")
    with card("set_refresh"):
        card_title("Data refresh", "Dataset and collection reads are cached briefly for speed.")
        if st.button("Clear cached data and reload", key="adm_set_clear"):
            st.cache_data.clear()
            st.rerun()


# =========================================================
# ACTIVITY LOGS
# =========================================================
def render_logs():
    logs = get_audit_logs()
    if logs is None:
        empty_box("Audit log unavailable", "The audit-log collection could not be read.")
        return
    if logs.empty:
        empty_box(
            "No activity recorded yet",
            "Account deletions and administrator changes made from this dashboard "
            "are recorded here from now on. Passwords are never logged.",
        )
        return

    c1, c2 = st.columns([2, 1])
    term = c1.text_input("Search activity", key="adm_log_search").strip().lower()
    categories = ["All"] + sorted(logs["Category"].dropna().astype(str).unique())
    category = c2.selectbox("Category", categories, key="adm_log_cat")

    shown = logs
    if category != "All":
        shown = shown[shown["Category"].astype(str) == category]
    if term:
        hay = shown[["Admin", "Action", "Category", "Target"]].astype(str).agg(" ".join, axis=1).str.lower()
        shown = shown[hay.str.contains(term, regex=False)]

    if shown.empty:
        empty_box("No matching activity", "Try a different search or category.")
        return

    page = paginate(shown, "adm_logs")
    display = page.copy()
    display["Time"] = display["Time"].map(lambda v: fmt_dt(v, True))
    st.dataframe(display, hide_index=True, use_container_width=True)

    export = shown.copy()
    export["Time"] = export["Time"].map(lambda v: fmt_dt(v, True))
    st.download_button("⬇  Export activity log (CSV)", data=to_csv_bytes(export),
                       file_name="ai_autoinsight_admin_activity.csv", mime="text/csv", key="adm_log_export")


# =========================================================
# ROUTER
# =========================================================
RENDERERS = {
    "Overview": render_overview,
    "User Management": render_users,
    "Vehicle Management": render_vehicles,
    "Platform Analytics": render_analytics,
    "AI & Model Monitoring": render_models,
    "Enquiries & Feedback": render_feedback,
    "Reports": render_reports,
    "Admin Management": render_admins,
    "Settings": render_settings,
    "Activity Logs": render_logs,
}

flash = st.session_state.pop("adm_flash", None)
if flash:
    getattr(st, flash[0], st.info)(flash[1])

if section != "Overview":
    section_title(SECTION_META[section][2], SECTION_META[section][3])

try:
    RENDERERS[section]()
except Exception as exc:
    st.error("This section could not be displayed.")
    with st.expander("Error details"):
        st.code(f"{type(exc).__name__}: {exc}")


# =========================================================
# FOOTER
# =========================================================
st.markdown(
    f"""
    <div style="text-align:center;color:{MUTED};font-size:12px;padding:28px 0 6px">
        <b>AI-AutoInsight</b> · Admin Dashboard<br>
        Smarter decisions. Better drives.
    </div>
    """,
    unsafe_allow_html=True,
)