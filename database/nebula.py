import streamlit as st
import streamlit.components.v1 as components
import pandas as pd
import html
import math
from pathlib import Path
import base64
import re
import os
import requests
import textwrap
from dotenv import load_dotenv
# =========================================================
# AI-AUTOINSIGHT — GLOBAL THEME
# =========================================================

THEMES = {
    "Light": {
        "bg": "#F7F8F3",
        "surface": "#FFFFFF",
        "surface_alt": "#EEF3EC",
        "text": "#18332E",
        "muted": "#71817A",
        "primary": "#064E43",
        "primary_hover": "#073B37",
        "accent": "#087A65",
        "border": "#E2E9E1",
        "sidebar": "#F1F5EF",
    },
    "Dark": {
        "bg": "#101B18",
        "surface": "#182722",
        "surface_alt": "#20362E",
        "text": "#F1F4ED",
        "muted": "#AABBB0",
        "primary": "#69B39A",
        "primary_hover": "#8BCBB2",
        "accent": "#83CDB3",
        "border": "#30483E",
        "sidebar": "#14221D",
    },
}


def get_theme():
    theme_name = st.session_state.get("appearance", "Light")
    return THEMES.get(theme_name, THEMES["Light"])


THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@400;500;600;700;800&display=swap');

:root {
    --nd-bg: #F7F8F3;
    --nd-surface: #FFFFFF;
    --nd-surface-alt: #EEF3EC;
    --nd-text: #18332E;
    --nd-muted: #71817A;
    --nd-primary: #064E43;
    --nd-accent: #087A65;
    --nd-border: #E2E9E1;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

.stApp {
    background: var(--nd-bg);
    color: var(--nd-text);
}

.block-container {
    max-width: 1440px;
    padding: 0rem 3.2rem 3rem !important;
}

h1, h2, h3, h4 {
    font-family: 'Manrope', sans-serif !important;
    color: var(--nd-text);
    letter-spacing: -0.7px;
}

p, label, span, div {
    font-family: 'DM Sans', sans-serif;
}

/* Default sidebar styling for normal website pages */
[data-testid="stSidebar"] {
    background: var(--nd-surface);
    border-right: 1px solid var(--nd-border);
}

/* Default sidebar text */
[data-testid="stSidebar"] * {
    color: var(--nd-text);
}

/* Admin sidebar styling */
[data-testid="stSidebar"].admin-sidebar {
    background: linear-gradient(180deg, #064E43 0%, #04382F 100%) !important;
    border-right: none !important;
}

.stButton > button {
    background: var(--nd-primary);
    color: white;
    border: 1px solid var(--nd-primary);
    border-radius: 9px;
    padding: 0.65rem 1.25rem;
    font-weight: 700;
    transition: all .2s ease;
}

.stButton > button:hover {
    background: var(--nd-accent);
    border-color: var(--nd-accent);
    color: white;
    transform: translateY(-1px);
}

.stTextInput input,
.stNumberInput input,
.stSelectbox div[data-baseweb="select"],
.stMultiSelect div[data-baseweb="select"],
.stTextArea textarea {
    border-radius: 9px !important;
}

[data-testid="stMetric"] {
    background: var(--nd-surface);
    border: 1px solid var(--nd-border);
    padding: 18px;
    border-radius: 13px;
}

[data-testid="stMetricLabel"] {
    color: var(--nd-muted);
}

[data-testid="stMetricValue"] {
    color: var(--nd-primary);
    font-weight: 800;
}

hr {
    border-color: var(--nd-border);
}

.nd-page-header {
    margin: 10px 0 25px;
}

.nd-page-header h1 {
    font-size: 34px;
    font-weight: 800;
    margin-bottom: 5px;
}

.nd-page-header p {
    color: var(--nd-muted);
    font-size: 15px;
    margin-top: 0;
}

.nd-section-title {
    font-size: 24px;
    font-weight: 800;
    margin: 30px 0 15px;
}

.nd-card {
    background: var(--nd-surface);
    border: 1px solid var(--nd-border);
    border-radius: 15px;
    padding: 21px;
    height: 100%;
    box-shadow: 0 5px 18px rgba(20, 55, 42, .035);
}

.nd-card h3 {
    font-size: 17px;
    margin: 8px 0;
}

.nd-card p {
    color: var(--nd-muted);
    font-size: 14px;
    line-height: 1.65;
}

.nd-kpi {
    background: var(--nd-surface);
    border: 1px solid var(--nd-border);
    border-radius: 13px;
    padding: 18px;
}

.nd-kpi-label {
    color: var(--nd-muted);
    font-size: 13px;
}

.nd-kpi-value {
    color: var(--nd-primary);
    font-size: 25px;
    font-weight: 800;
    margin-top: 6px;
}

/* =========================================
   PREMIUM AI-AUTOINSIGHT FOOTER
========================================= */

.nd-footer {
    margin-top: 0;
    width: 100%;
    overflow: hidden;
    border-radius: 18px 18px 0 0;
    background: #064E43;
    color: #FFFFFF;
    font-family: 'DM Sans', sans-serif;
}

.nd-footer-main {
    padding: 38px 35px 30px;
    display: grid;
    grid-template-columns: 1.5fr 1fr 1fr;
    gap: 35px;
}

.nd-footer-brand {
    font-family: 'Manrope', sans-serif;
    font-size: 21px;
    font-weight: 800;
    color: #FFFFFF;
    letter-spacing: .5px;
}

.nd-footer-tagline {
    color: #D9BC82;
    font-size: 9px;
    font-weight: 800;
    letter-spacing: 1.5px;
    margin-top: 6px;
}

.nd-footer-description {
    color: #D7E8DF;
    font-size: 13px;
    line-height: 1.8;
    margin-top: 15px;
    max-width: 340px;
}

.nd-footer-heading {
    color: #D9BC82;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 1px;
    margin-bottom: 15px;
}

.nd-footer-link {
    color: #E3EEE8;
    font-size: 13px;
    line-height: 2.2;
}

.nd-footer-bottom {
    border-top: 1px solid rgba(255,255,255,.17);
    padding: 17px 30px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    color: #D7E8DF;
    font-size: 11px;
}

.nd-footer-bottom span:last-child {
    color: #D9BC82;
}

@media(max-width: 700px) {
    .nd-footer-main {
        grid-template-columns: 1fr 1fr;
        padding: 28px 20px;
        gap: 25px;
    }

    .nd-footer-about {
        grid-column: 1 / -1;
    }

    .nd-footer-bottom {
        justify-content: center;
        text-align: center;
    }
}

@media (max-width: 768px) {
    .block-container {
        padding: 1rem 1rem 2rem;
    }
    .nd-page-header h1 {
        font-size: 27px;
    }
}
/* Hide Streamlit's built-in multipage navigation only */
[data-testid="stSidebarNav"] {
    display: none !important;
}

/* Hide Streamlit's black top toolbar/header */
header[data-testid="stHeader"] {
    display: none !important;
}

[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"] {
    display: none !important;
}


</style>
"""


def inject_theme():
    theme = get_theme()

    css_variables = f"""
    <style>
    :root {{
        --nd-bg: {theme['bg']};
        --nd-surface: {theme['surface']};
        --nd-surface-alt: {theme['surface_alt']};
        --nd-text: {theme['text']};
        --nd-muted: {theme['muted']};
        --nd-primary: {theme['primary']};
        --nd-accent: {theme['accent']};
        --nd-border: {theme['border']};
    }}
    </style>
    """

    st.markdown(THEME_CSS, unsafe_allow_html=True)
    st.markdown(css_variables, unsafe_allow_html=True)

# =========================================================
# MAINTENANCE RISK COLORS
# =========================================================

RISK_COLORS = {
    "Low": "#2E8B57",
    "Moderate": "#D9A441",
    "High": "#D9534F",
}

# =========================================================
# COMMON FORMATTING
# =========================================================

def format_inr(value):
    try:
        value = float(value)
        if value >= 10000000:
            return f"₹{value / 10000000:.2f} Cr"
        if value >= 100000:
            return f"₹{value / 100000:.2f} Lakh"
        return f"₹{value:,.0f}"
    except (TypeError, ValueError):
        return "Price unavailable"


def _esc(value):
    return html.escape(str(value))


def _md(value):
    st.markdown(value, unsafe_allow_html=True)


# =========================================================
# COMMON PAGE COMPONENTS
# =========================================================

def page_header(title, subtitle="", eyebrow="AI-AUTOINSIGHT"):
    st.markdown(
        f"""
        <div class="nd-page-header">
            <div style="
                color:var(--nd-accent);
                font-size:11px;
                font-weight:800;
                letter-spacing:2px;
                margin-bottom:8px;">
                {_esc(eyebrow)}
            </div>
            <h1>{_esc(title)}</h1>
            <p>{_esc(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True
    )


def section(title, subtitle=None):
    st.markdown(
        f'<div class="nd-section-title">{_esc(title)}</div>',
        unsafe_allow_html=True
    )
    if subtitle:
        st.caption(subtitle)


def kpi_grid(items):
    columns = st.columns(len(items))

    for column, item in zip(columns, items):
        with column:
            label = _esc(item.get("label", ""))
            value = _esc(item.get("value", "—"))
            delta = item.get("delta", "")

            st.markdown(
                f"""
                <div class="nd-kpi">
                    <div class="nd-kpi-label">{label}</div>
                    <div class="nd-kpi-value">{value}</div>
                    <div style="color:var(--nd-muted);font-size:12px;">
                        {_esc(delta)}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )


def insight_panel(title, message, icon="✦"):
    st.markdown(
        f"""
        <div class="nd-card">
            <div style="font-size:22px;margin-bottom:8px;">{_esc(icon)}</div>
            <h3>{_esc(title)}</h3>
            <p>{_esc(message)}</p>
        </div>
        """,
        unsafe_allow_html=True
    )


def empty_state(title, message):
    st.markdown(
        f"""
        <div class="nd-card" style="text-align:center;padding:35px;">
            <div style="font-size:30px;">⌕</div>
            <h3>{_esc(title)}</h3>
            <p>{_esc(message)}</p>
        </div>
        """,
        unsafe_allow_html=True
    )



def footer():
    footer_html = """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <style>
            * {
                box-sizing: border-box;
            }

            body {
                margin: 0;
                padding: 0;
                font-family: Arial, sans-serif;
                background: transparent;
            }

            .nd-footer {
                width: 100%;
                overflow: hidden;
                border-radius: 18px 18px 0 0;
                background: #064E43;
                color: #FFFFFF;
            }

            .nd-footer-main {
                padding: 35px 32px 28px;
                display: grid;
                grid-template-columns: 1.5fr 1fr 1fr;
                gap: 35px;
            }

            .nd-footer-brand {
                font-size: 21px;
                font-weight: 800;
                color: #FFFFFF;
            }

            .nd-footer-tagline {
                color: #D9BC82;
                font-size: 9px;
                font-weight: 800;
                letter-spacing: 1.5px;
                margin-top: 7px;
            }

            .nd-footer-description {
                color: #D7E8DF;
                font-size: 13px;
                line-height: 1.8;
                margin-top: 15px;
                max-width: 340px;
            }

            .nd-footer-heading {
                color: #D9BC82;
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 1px;
                margin-bottom: 13px;
            }

            .nd-footer-link {
                color: #E3EEE8;
                font-size: 13px;
                line-height: 2.2;
            }

            .nd-footer-bottom {
                border-top: 1px solid rgba(255,255,255,.17);
                padding: 17px 30px;
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 12px;
                flex-wrap: wrap;
                color: #D7E8DF;
                font-size: 11px;
            }

            .nd-footer-bottom span:last-child {
                color: #D9BC82;
            }

            @media(max-width: 650px) {
                .nd-footer-main {
                    grid-template-columns: 1fr 1fr;
                    padding: 25px 20px;
                    gap: 22px;
                }

                .nd-footer-about {
                    grid-column: 1 / -1;
                }

                .nd-footer-bottom {
                    justify-content: center;
                    text-align: center;
                }
            }
        </style>
    </head>

    <body>
        <footer class="nd-footer">

            <div class="nd-footer-main">

                <div class="nd-footer-about">
                    <div class="nd-footer-brand">AI-AutoInsight</div>

                    <div class="nd-footer-tagline">
                        SMARTER CAR BUYING WITH AI
                    </div>

                    <div class="nd-footer-description">
                        Discover quality used cars, understand their
                        market value and make confident decisions
                        with intelligent automotive insights.
                    </div>
                </div>

                <div>
                    <div class="nd-footer-heading">EXPLORE</div>
                    <div class="nd-footer-link">
                        Find Used Cars<br>
                        Check Car Price<br>
                        Compare Cars<br>
                        AI Car Advisor
                    </div>
                </div>

                <div>
                    <div class="nd-footer-heading">OUR SERVICES</div>
                    <div class="nd-footer-link">
                        Fuel & EV Explorer<br>
                        Car Care & Resale<br>
                        AI Car Advisor<br>
                        Nearby Insights
                    </div>
                </div>

            </div>

            <div class="nd-footer-bottom">
                <span>&copy; 2026 AI-AutoInsight. All rights reserved.</span>
                <span>Smarter Decisions. Better Drives.</span>
            </div>

        </footer>
    </body>
    </html>
    """

    components.html(
        footer_html,
        height=310,
        scrolling=False
    )


def site_footer():
    footer()



def style_fig(fig, height=380):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="DM Sans", color=get_theme()["text"]),
        margin=dict(l=15, r=15, t=35, b=15),
    )
    return fig


def show_fig(fig, height=380):
    fig = style_fig(fig, height)
    st.plotly_chart(fig, use_container_width=True)

# =========================================================
# AI-AUTOINSIGHT — NAVIGATION & MARKETPLACE
# =========================================================

HOME = "Home"

NAV_PAGES = [
    ("Used Cars", "used_cars.py"),
    ("Predict Price", "price_prediction.py"),
    ("Compare Cars", "comparison.py"),
    ("EV Explorer", "ev_analytics.py"),
    ("Car Care", "maintenance.py"),
    ("AI Advisor", "ai_advisor.py"),
]

ACCOUNT_PAGES = [
    ("My Dashboard", "dashboard.py"),
    ("Recommendations", "recommendations.py"),
    ("Map & Nearby", "map_view.py"),
]

SESSION_KEYS = [
    "logged_in",
    "user",
    "username",
    "email",
    "role",
]


def current_role():
    user = st.session_state.get("user", {})

    if isinstance(user, dict):
        return str(user.get("role", "user")).lower()

    return str(st.session_state.get("role", "user")).lower()


def _is_logged_in():
    return bool(st.session_state.get("logged_in", False))


def logout():
    for key in SESSION_KEYS:
        if key in st.session_state:
            del st.session_state[key]

    st.session_state["page"] = HOME
    st.rerun()


def _first_existing(paths):
    for path in paths:
        if Path(path).exists():
            return str(path)

    return None


# =========================================================
# NAVIGATION HELPERS
# =========================================================



def _page(page_file):
    """Navigate to an existing Streamlit page."""

    project_root = Path(__file__).resolve().parent.parent

    # Accept both 'ev_analytics.py' and 'pages/ev_analytics.py'
    filename = Path(page_file).name
    relative_path = f"pages/{filename}"
    full_path = project_root / relative_path

    if not full_path.is_file():
        st.error(f"Page not found: {full_path}")
        return

    try:
        st.switch_page(relative_path)
    except Exception as error:
        st.error(f"Unable to open {filename}: {error}")




def _brand_html():
    return """
    <div class="nd-premium-brand">
        <div class="nd-logo-mark">
            <svg viewBox="0 0 64 64" width="39" height="39"
                 fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M8 39L14 23C15 20 18 18 22 18H42
                         C46 18 49 20 50 23L56 39V48H8V39Z"
                      stroke="#D9BC82" stroke-width="3"
                      stroke-linejoin="round"/>
                <path d="M16 35H48L44 24H20L16 35Z"
                      stroke="#D9BC82" stroke-width="2.5"
                      stroke-linejoin="round"/>
                <circle cx="19" cy="45" r="4" fill="#D9BC82"/>
                <circle cx="45" cy="45" r="4" fill="#D9BC82"/>
            </svg>
        </div>

        <div class="nd-brand-copy">
            <div class="nd-brand-name">
                NEBULA <span>DRIVE</span>
            </div>
            <div class="nd-brand-caption">
                AI-AUTOINSIGHT · SMARTER CAR BUYING
            </div>
        </div>
    </div>
    """

    



def render_nav(dark_sidebar=False):
    """Compatibility wrapper: render the same website navbar on every page."""
    active = st.session_state.get("active_page", st.session_state.get("page", ""))
    top_nav(active=active)


# =========================================================
# LOGIN / ADMIN ACCESS HELPERS
# =========================================================


def require_login():
    if not _is_logged_in():
        st.warning("Please sign in to access this page.")

        if st.button("Go to Login", key="require_login_button"):
            _page("login.py")

        st.stop()



def require_admin():
    require_login()

    if current_role() not in ["admin", "administrator"]:
        st.error("You do not have permission to access this page.")
        st.stop()


# =========================================================
# MARKETPLACE CSS
# =========================================================

MARKET_CSS = """
<style>

.nd-brand {
    display:flex;
    align-items:center;
    gap:11px;
    padding:8px 0 18px;
}

.nd-brand-symbol {
    background:var(--nd-primary);
    color:white;
    height:39px;
    width:39px;
    border-radius:10px;
    display:flex;
    align-items:center;
    justify-content:center;
    font-size:23px;
    font-weight:800;
}

.nd-brand-name {
    font-size:14px;
    font-weight:800;
    color:var(--nd-text);
    letter-spacing:1px;
}

.nd-brand-caption {
    font-size:8px;
    color:var(--nd-muted);
    letter-spacing:1px;
    margin-top:3px;
}

.nd-topbar {
    display:flex;
    align-items:center;
    justify-content:space-between;
    padding:12px 0 20px;
    border-bottom:1px solid var(--nd-border);
    margin-bottom:20px;
}

.nd-topbar-links {
    display:flex;
    align-items:center;
    gap:25px;
    font-size:13px;
    font-weight:700;
}

.nd-topbar-links a {
    color:var(--nd-text);
    text-decoration:none;
}

.nd-topbar-links a:hover {
    color:var(--nd-accent);
}

.nd-hero {
    position: relative;
    overflow: hidden;
    min-height: 470px;
    width: 100%;
    border-radius: 20px;
    box-sizing: border-box;

    background-color: #064E43;

    background-image:
        linear-gradient(
            90deg,
            rgba(4, 48, 39, 1) 0%,
            rgba(4, 48, 39, 0.98) 30%,
            rgba(4, 48, 39, 0.88) 45%,
            rgba(4, 48, 39, 0.35) 68%,
            rgba(4, 48, 39, 0.02) 100%
        ),
        var(--nd-hero-image);

    background-repeat: no-repeat;
    background-size: cover, 68% auto;
    background-position: center, right center;

    display: flex;
    align-items: center;
    padding: 55px;
    margin: 15px 0 35px;
    color: white;
}

.nd-hero-content {
    width: 43%;
    max-width: 520px;
    margin-left: auto;
    position: relative;
    z-index: 2;
}

.nd-hero {
    min-height: 490px;
    border-radius: 20px;
    overflow: hidden;
    display: flex;
    align-items: center;
    padding: 55px;
    box-sizing: border-box;
    margin: 15px 0 35px;
    color: white;
}

.nd-hero-eyebrow {
    color: #C4E4D5;
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2px;
    margin-bottom: 18px;
}

.nd-hero h1 {
    color: white !important;
    font-size: clamp(36px, 4vw, 53px);
    line-height: 1.12;
    font-weight: 800;
    margin-bottom: 18px;
}

.nd-hero p {
    color: #E0EEE6;
    font-size: 15px;
    line-height: 1.8;
}

.nd-hero-note {
    color: #C4E4D5;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 2px;
    margin-top: 25px;
}

@media(max-width: 768px) {
    .nd-hero {
        min-height: 570px;
        padding: 25px;
        align-items: flex-end;
        background-position: center !important;
    }

    .nd-hero-content {
        width: 100%;
        max-width: 100%;
        margin-left: 0;
    }
}


/* =========================================
   UNIFORM EXPLORE AI-AUTOINSIGHT CARDS
========================================= */

.nd-feature-card {
    width: 100%;
    height: 205px;
    min-height: 205px;
    box-sizing: border-box;

    background: var(--nd-surface);
    border: 1px solid var(--nd-border);
    border-radius: 15px;

    padding: 21px 20px;

    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: flex-start;

    overflow: hidden;

    transition:
        transform .2s ease,
        box-shadow .2s ease,
        border-color .2s ease;
}

.nd-feature-card:hover {
    transform: translateY(-4px);
    border-color: var(--nd-accent);
    box-shadow: 0 12px 30px rgba(10,50,35,.09);
}

/* Equal icon dimensions */

.nd-feature-icon {
    width: 43px;
    height: 43px;
    min-width: 43px;
    min-height: 43px;

    flex-shrink: 0;

    border-radius: 12px;
    background: var(--nd-surface-alt);
    color: var(--nd-primary);

    display: flex;
    align-items: center;
    justify-content: center;

    font-size: 22px;
    font-weight: 700;

    margin: 0 0 14px 0;
}

/* Consistent heading alignment */

.nd-feature-card h3 {
    width: 100%;
    min-height: 24px;

    font-size: 15px;
    line-height: 1.45;
    font-weight: 800;

    color: var(--nd-text);

    margin: 0 0 8px 0;
}

/* Consistent description */

.nd-feature-card p {
    width: 100%;

    color: var(--nd-muted);
    font-size: 13px;
    line-height: 1.55;

    margin: 0;
}

/* Responsive layout */

@media (max-width: 768px) {
    .nd-feature-card {
        height: 195px;
        min-height: 195px;
        padding: 18px;
    }
}

@media (max-width: 480px) {
    .nd-feature-card {
        height: 185px;
        min-height: 185px;
        padding: 16px;
    }
}


/* POPULAR BRAND SECTION */

.nd-brand-strip {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 18px;
    margin: 25px 0;
}

.nd-brand-item {
    background: var(--nd-surface);
    border: 1px solid var(--nd-border);
    border-radius: 16px;
    min-height: 135px;
    padding: 20px;

    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 12px;

    transition: all 0.3s ease;
}

.nd-brand-item:hover {
    transform: translateY(-5px);
    border-color: var(--nd-accent);
    box-shadow: 0 10px 25px rgba(6, 78, 67, 0.12);
}

.nd-brand-logo {
    width: 55px;
    height: 55px;
    display: flex;
    align-items: center;
    justify-content: center;
}

.nd-brand-logo img {
    width: 48px;
    height: 48px;
    object-fit: contain;
}

.nd-brand-fallback {
    display: none;
    width: 45px;
    height: 45px;
    border: 1px solid var(--nd-border);
    border-radius: 50%;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    color: var(--nd-accent);
}

.nd-brand-name {
    font-size: 14px;
    font-weight: 700;
    color: var(--nd-text);
    text-align: center;
}

@media(max-width: 768px) {
    .nd-brand-strip {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}


.nd-car-card {
    background:var(--nd-surface);
    border:1px solid var(--nd-border);
    border-radius:15px;
    overflow:hidden;
    height:100%;
}

.nd-car-image {
    height:190px;
    width:100%;
    object-fit:cover;
    background:var(--nd-surface-alt);
}

.nd-car-body {
    padding:17px;
}

.nd-car-title {
    font-size:17px;
    font-weight:800;
    color:var(--nd-text);
}

.nd-car-meta {
    font-size:12px;
    color:var(--nd-muted);
    margin-top:8px;
}

.nd-car-price {
    font-size:21px;
    font-weight:800;
    color:var(--nd-primary);
    margin-top:12px;
}

.nd-tag {
    display:inline-block;
    background:var(--nd-surface-alt);
    color:var(--nd-primary);
    padding:5px 9px;
    border-radius:6px;
    font-size:10px;
    font-weight:800;
    margin-bottom:10px;
}

.nd-heading {
    display:flex;
    justify-content:space-between;
    align-items:end;
    gap:15px;
    margin:35px 0 17px;
}

.nd-heading h2 {
    font-size:25px;
    margin:0;
    font-weight:800;
}

.nd-heading p {
    color:var(--nd-muted);
    font-size:13px;
    margin:5px 0 0;
}

@media(max-width:768px) {
    .nd-hero {
        padding:28px;
        min-height:390px;
    }

    .nd-hero h1 {
        font-size:34px;
    }

    .nd-topbar {
        flex-wrap:wrap;
    }

    .nd-topbar-links {
        gap:12px;
        flex-wrap:wrap;
    }

    /* =========================================
   PREMIUM NEBULA DRIVE NAVIGATION
========================================= */

.nd-premium-brand {
    display: flex;
    align-items: center;
    gap: 12px;
    min-height: 55px;
}

.nd-logo-mark {
    width: 49px;
    height: 49px;
    border-radius: 14px;
    background: #064E43;
    border: 1px solid #C7AC76;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 5px 15px rgba(6, 78, 67, .15);
    flex-shrink: 0;
}

.nd-brand-copy {
    display: flex;
    flex-direction: column;
    gap: 4px;
}

.nd-brand-name {
    color: var(--nd-text);
    font-family: 'Manrope', sans-serif;
    font-size: 19px;
    font-weight: 800;
    letter-spacing: 1.1px;
    white-space: nowrap;
}

.nd-brand-name span {
    color: #B69A62;
}

.nd-brand-caption {
    color: var(--nd-muted);
    font-size: 8px;
    font-weight: 700;
    letter-spacing: 1.35px;
    white-space: nowrap;
}

/* Navigation containers */

.nd-nav-top {
    background: var(--nd-surface);
    border: 1px solid var(--nd-border);
    border-radius: 16px 16px 0 0;
    padding: 9px 17px 3px;
    margin-top: 5px;
}

.nd-nav-bottom {
    background: var(--nd-surface);
    border: 1px solid var(--nd-border);
    border-top: 1px solid rgba(182,154,98,.3);
    border-radius: 0 0 16px 16px;
    padding: 5px 17px 8px;
    margin-bottom: 25px;
    box-shadow: 0 8px 22px rgba(20,50,40,.055);
}

/* Top row buttons */

.nd-nav-top [data-testid="stButton"] button {
    background: transparent !important;
    color: var(--nd-muted) !important;
    border: none !important;
    box-shadow: none !important;
    font-size: 12px;
    font-weight: 600;
    padding: 7px 5px;
    min-height: 35px;
}

.nd-nav-top [data-testid="stButton"] button:hover {
    color: var(--nd-accent) !important;
    transform: none;
}

/* Main navigation buttons */
.st-key-nd-nav-bottom button {
    background: transparent !important;
    color: #29443D !important;
    border: 1px solid transparent !important;
    border-radius: 8px !important;
    box-shadow: none !important;
    font-weight: 600 !important;
    transition: all 0.2s ease;
}

/* Hover effect */
.st-key-nd-nav-bottom button:hover {
    background: #E8F0E9 !important;
    color: #075B4D !important;
    border-color: #D4E3D7 !important;
}

/* Popover buttons */
.st-key-nd-nav-bottom [data-testid="stPopover"] button {
    background: transparent !important;
    color: #29443D !important;
}

/* Remove unwanted focus outline */
.st-key-nd-nav-bottom button:focus {
    box-shadow: none !important;
}

/* Active navigation */

.nd-nav-bottom button[kind="primary"] {
    color: var(--nd-accent) !important;
    background: var(--nd-surface-alt) !important;
    border-bottom: 2px solid #B69A62 !important;
    border-radius: 8px 8px 3px 3px !important;
}

/* Login and register */

.nd-login-btn [data-testid="stButton"] button {
    border: 1px solid var(--nd-primary) !important;
    background: transparent !important;
    color: var(--nd-primary) !important;
    border-radius: 8px !important;
    font-weight: 700;
}

.nd-register-btn [data-testid="stButton"] button {
    background: var(--nd-primary) !important;
    color: white !important;
    border: 1px solid var(--nd-primary) !important;
    border-radius: 8px !important;
    font-weight: 700;
}

/* Dropdown menus */

[data-testid="stPopoverBody"] {
    border-radius: 12px !important;
    border: 1px solid var(--nd-border) !important;
    box-shadow: 0 12px 30px rgba(0,0,0,.12) !important;
}

[data-testid="stPopoverBody"] button {
    text-align: left !important;
    font-size: 13px !important;
    border-radius: 8px !important;
}

/* Mobile layout */

@media(max-width: 850px) {
    .nd-nav-top,
    .nd-nav-bottom {
        padding-left: 8px;
        padding-right: 8px;
    }

    .nd-brand-name {
        font-size: 16px;
    }

    .nd-brand-caption {
        font-size: 7px;
    }
}

}
</style>
"""


def inject_market_css():
    st.markdown(MARKET_CSS, unsafe_allow_html=True)


NAVBAR_CSS = """
<style>
/* Two-row AI-AutoInsight navbar */
/* Fixed AI-AutoInsight Navbar */
.st-key-nd_main_nav {
    position: fixed !important;
    top: 12px !important;  /* Navbar ko thoda neeche */
    left: 50% !important;
    transform: translateX(-50%) !important;

    width: calc(100% - 6.4rem) !important;
    max-width: 1440px !important;

    z-index: 999999 !important;
    overflow: visible !important;

    background: #FFFFFF !important;
    border: 1px solid #E2E9E1 !important;
    border-radius: 15px !important;

    margin: 0 !important;
    padding: 13px 22px 0 !important;

    box-shadow: 0 5px 20px rgba(6, 78, 67, .10) !important;
}

/* Mobile navbar width */
@media (max-width: 768px) {
    .st-key-nd_main_nav {
        width: calc(100% - 20px) !important;
        padding: 10px 12px 0 !important;
    }
}
.st-key-nd_nav_top_row [data-testid="stHorizontalBlock"],
.st-key-nd_nav_bottom_row [data-testid="stHorizontalBlock"] {
    align-items: center !important;
    gap: 12px !important;
}
.st-key-nd_nav_top_row { padding-bottom: 11px !important; }
.st-key-nd_nav_bottom_row {
    border-top: 1px solid #EDF0EB !important;
    padding: 7px 0 9px !important;
}

/* Brand */
.st-key-nd_main_nav .nd-nav-brand {
    display:flex; align-items:center; gap:11px; min-width:0;
}
.st-key-nd_main_nav .nd-nav-brand img,
.st-key-nd_main_nav .nd-nav-brand-mark {
    width:45px; height:45px; object-fit:contain; flex-shrink:0;
}
.st-key-nd_main_nav .nd-nav-brand-mark {
    border-radius:11px; background:#064E43; color:#D9BC82;
    display:flex; align-items:center; justify-content:center;
    font-size:21px; font-weight:800;
}
.st-key-nd_main_nav .nd-nav-brand-name {
    color:#064E43; font-family:'Manrope',sans-serif; font-size:18px;
    font-weight:800; line-height:1.15; white-space:nowrap;
}
.st-key-nd_main_nav .nd-nav-brand-tagline {
    color:#71817A; font-size:8px; font-weight:700;
    letter-spacing:1.15px; margin-top:4px; white-space:nowrap;
}

/* Main navigation links */
.st-key-nd_nav_bottom_row [data-testid="stButton"] button {
    min-height:38px !important; height:38px !important;
    padding:5px 9px !important; border:1px solid transparent !important;
    border-radius:0 !important; background:#FFFFFF !important;
    color:#29443D !important; box-shadow:none !important;
    font-size:13px !important; font-weight:600 !important;
    white-space:nowrap !important;
}
.st-key-nd_nav_bottom_row [data-testid="stButton"] button:hover {
    color:#064E43 !important; background:#FFFFFF !important;
    border-bottom:2px solid #D9BC82 !important;
}
.st-key-nd_nav_bottom_row [data-testid="stButton"] button[kind="primary"] {
    color:#064E43 !important; background:#FFFFFF !important;
    border:1px solid transparent !important;
    border-bottom:2px solid #B69A62 !important; font-weight:700 !important;
}

/* More trigger looks exactly like a normal navigation link */
.st-key-nd_nav_bottom_row .st-key-nd_nav_more_toggle button {
    min-height:38px !important; height:38px !important;
    padding:5px 9px !important; border:1px solid transparent !important;
    border-radius:0 !important; background:#FFFFFF !important;
    color:#29443D !important; box-shadow:none !important;
    font-size:13px !important; font-weight:600 !important;
}
.st-key-nd_nav_bottom_row .st-key-nd_nav_more_toggle button:hover {
    color:#064E43 !important; background:#FFFFFF !important;
    border-bottom:2px solid #D9BC82 !important;
}

/* Account buttons — shared sizing */
.st-key-nd_nav_top_row .st-key-nd_nav_login button,
.st-key-nd_nav_top_row .st-key-nd_nav_register button,
.st-key-nd_nav_top_row .st-key-nd_nav_account button,
.st-key-nd_nav_top_row .st-key-nd_nav_logout button {
    min-height:40px !important;
    height:40px !important;
    width:100% !important;
    border-radius:9px !important;
    font-size:13px !important;
    font-weight:700 !important;
    box-shadow:none !important;
    white-space:nowrap !important;
    transition:all .2s ease !important;
}

/* My Account — premium forest-green button */
.st-key-nd_nav_top_row .st-key-nd_nav_account button {
    background:#064E43 !important;
    color:#FFFFFF !important;
    border:1px solid #064E43 !important;
}

.st-key-nd_nav_top_row .st-key-nd_nav_account button:hover {
    background:#087A65 !important;
    color:#FFFFFF !important;
    border-color:#087A65 !important;
}

/* Logout — subtle champagne/cream outline */
.st-key-nd_nav_top_row .st-key-nd_nav_logout button {
    background:#F7F8F3 !important;
    color:#6F5940 !important;
    border:1px solid #D9BC82 !important;
}

.st-key-nd_nav_top_row .st-key-nd_nav_logout button:hover {
    background:#F1EBDD !important;
    color:#064E43 !important;
    border-color:#B69A62 !important;
}

/* Login */
.st-key-nd_nav_top_row .st-key-nd_nav_login button {
    background:#FFFFFF !important;
    color:#064E43 !important;
    border:1px solid #064E43 !important;
}

.st-key-nd_nav_top_row .st-key-nd_nav_login button:hover {
    background:#F1F5EF !important;
    color:#064E43 !important;
}

/* Register */
.st-key-nd_nav_top_row .st-key-nd_nav_register button {
    background:#064E43 !important;
    color:#FFFFFF !important;
    border:1px solid #064E43 !important;
}

.st-key-nd_nav_top_row .st-key-nd_nav_register button:hover {
    background:#087A65 !important;
    border-color:#087A65 !important;
}

/* Custom dropdown: stays inside the navbar DOM, so theme styles apply reliably */
.st-key-nd_more_menu {
    position:absolute !important;
    z-index:9999 !important;
    top:100% !important;
    right:22px !important;
    width:285px !important;
    max-width:calc(100vw - 40px) !important;
    background:#FFFFFF !important;
    border:1px solid #E2E9E1 !important;
    border-radius:12px !important;
    padding:13px 14px 12px !important;
    margin-top:5px !important;
    box-shadow:0 12px 30px rgba(20,50,40,.14) !important;
}
.st-key-nd_more_menu [data-testid="stMarkdown"],
.st-key-nd_more_menu p,
.st-key-nd_more_menu strong {
    color:#064E43 !important;
}
.st-key-nd_more_menu [data-testid="stMarkdown"] p {
    font-size:13px !important; font-weight:700 !important;
    margin:1px 0 8px !important;
}
.st-key-nd_more_menu [data-testid="stButton"] button {
    width:100% !important; min-height:35px !important; height:35px !important;
    display:flex !important; justify-content:flex-start !important;
    text-align:left !important; padding:6px 9px !important;
    background:#FFFFFF !important; color:#29443D !important;
    border:1px solid transparent !important; border-radius:7px !important;
    box-shadow:none !important; font-size:13px !important;
    font-weight:500 !important;
}
.st-key-nd_more_menu [data-testid="stButton"] button:hover {
    background:#F1F5EF !important; color:#064E43 !important;
    border-color:#E2E9E1 !important;
}
.st-key-nd_more_menu [data-testid="stButton"] button p::first-letter {
    color:#B69A62 !important;
}
.st-key-nd_more_menu hr { border-color:#E8EEE8 !important; }

@media (max-width:850px) {
    .st-key-nd_main_nav { padding-left:12px !important; padding-right:12px !important; }
    .st-key-nd_nav_bottom_row { overflow-x:auto !important; }
    .st-key-nd_main_nav .nd-nav-brand-name { font-size:16px; }
    .st-key-nd_main_nav .nd-nav-brand-tagline { font-size:7px; }
}
/* EV page - My Account button text */
.st-key-nd_nav_top_row .st-key-nd_nav_account button,
.st-key-nd_nav_top_row .st-key-nd_nav_account button p {
    color: #FFFFFF !important;
}
</style>
"""

# =========================================================
# HERO IMAGE — PROJECT ROOT SUPPORT
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

image_path = PROJECT_ROOT / "hero_suv.jpg"

HERO_PHOTO_NAMES = [
    "hero_suv.jpg",
    "hero_suv.jpeg",
    "hero_suv.png",
    "hero_car.jpg",
    "hero_car.jpeg",
    "hero_car.png",
    "hero.jpg",
    "hero.png",
]


def find_hero_image():
    """Find the existing hero image without requiring an images folder."""

    search_locations = [
        PROJECT_ROOT,
        Path(__file__).resolve().parent,
        Path.cwd(),
        PROJECT_ROOT / "assets",
    ]

    for folder in search_locations:
        for filename in HERO_PHOTO_NAMES:
            image_path = folder / filename

            if image_path.is_file():
                return image_path

    return None




# =========================================================
# PROFESSIONAL TOP NAVIGATION
# =========================================================


def _find_nav_logo():
    """Locate the project's existing brand icon."""
    candidates = [
        PROJECT_ROOT / "assets" / "logo" / "ai_autoinsight_icon.png",
        PROJECT_ROOT / "assets" / "logo" / "ai_autoinsight_icon.jpg",
        PROJECT_ROOT / "assets" / "logo" / "ai_autoinsight_icon.jpeg",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _show_about_section():
    """Return to the homepage and open its existing About section."""
    st.session_state["website_section"] = "About"
    st.rerun()


def top_nav(active=None):
    if active is None:
        active = st.session_state.get("active_page", "Home")
    """Render the shared two-row AI-AutoInsight website navigation."""
    inject_market_css()
    st.markdown(NAVBAR_CSS, unsafe_allow_html=True)

    user = st.session_state.get("user", {})
    if not isinstance(user, dict):
        user = {}

    logged_in = _is_logged_in()
    role = str(user.get("role", st.session_state.get("role", ""))).lower()
    is_admin = role in ("admin", "administrator")

    with st.container(key="nd_main_nav"):
        # ROW 1: Brand on the left, account actions on the right.
        with st.container(key="nd_nav_top_row"):
            brand_col, account_col = st.columns(
                [5.2, 2.4],
                vertical_alignment="center",
                gap="small",
            )

            with brand_col:
                logo_path = _find_nav_logo()
                if logo_path:
                    encoded_logo = base64.b64encode(
                        logo_path.read_bytes()
                    ).decode("utf-8")
                    suffix = logo_path.suffix.lower()
                    mime = "image/png" if suffix == ".png" else "image/jpeg"
                    logo_html = (
                        f'<img src="data:{mime};base64,{encoded_logo}" '
                        'alt="AI-AutoInsight logo">'
                    )
                else:
                    logo_html = '<div class="nd-nav-brand-mark">AI</div>'

                st.markdown(
                    f"""
                    <div class="nd-nav-brand">
                        {logo_html}
                        <div>
                            <div class="nd-nav-brand-name">AI-AutoInsight</div>
                            <div class="nd-nav-brand-tagline">SMARTER CAR BUYING WITH AI</div>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with account_col:
                if logged_in:
                    account_label = "Admin" if is_admin else "My Account"
                    account_page = "admin_dashboard.py" if is_admin else "dashboard.py"
                    account_button_col, logout_col = st.columns(
                        [1, 1], vertical_alignment="center", gap="small"
                    )
                    with account_button_col:
                        if st.button(
                            account_label,
                            key="nd_nav_account",
                            use_container_width=True,
                        ):
                            _page(account_page)
                    with logout_col:
                        if st.button(
                            "Logout",
                            key="nd_nav_logout",
                            use_container_width=True,
                        ):
                            logout()
                else:
                    login_col, register_col = st.columns(
                        [1, 1], vertical_alignment="center", gap="small"
                    )
                    with login_col:
                        if st.button(
                            "Login",
                            key="nd_nav_login",
                            use_container_width=True,
                        ):
                            _page("login.py")
                    with register_col:
                        if st.button(
                            "Create Account",
                            key="nd_nav_register",
                            type="primary",
                            use_container_width=True,
                        ):
                            _page("register.py")

        # ROW 2: Customer-facing feature navigation only.
        with st.container(key="nd_nav_bottom_row"):
            home_col, cars_col, price_col, compare_col, care_col, more_col = st.columns(
                [0.85, 1.05, 1.05, 1.25, 0.95, 0.75],
                vertical_alignment="center",
                gap="small",
            )

            with home_col:
                if st.button(
                    "Home",
                    key="nd_nav_home",
                    type="primary" if active == "Home" else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["website_section"] = "Home"
                    st.switch_page("app.py")

            with cars_col:
                if st.button(
                    "Find Cars",
                    key="nd_nav_find_cars",
                    type="primary" if active in (
                        "Find Cars", "Used Cars", "Discover Cars"
                    ) else "secondary",
                    use_container_width=True,
                ):
                    _page("discover_cars.py")

            with price_col:
                if st.button(
                    "Check Price",
                    key="nd_nav_check_price",
                    type="primary" if active in (
                        "Check Price", "Price Prediction", "Price Intelligence"
                    ) else "secondary",
                    use_container_width=True,
                ):
                    _page("price_prediction.py")

            with compare_col:
                if st.button(
                    "Compare Cars",
                    key="nd_nav_compare_cars",
                    type="primary" if active in (
                        "Compare Cars", "Compare", "Comparison"
                    ) else "secondary",
                    use_container_width=True,
                ):
                    _page("comparison.py")

            with care_col:
                if st.button(
                    "Car Care",
                    key="nd_nav_car_care",
                    type="primary" if active in (
                        "Car Care", "Maintenance"
                    ) else "secondary",
                    use_container_width=True,
                ):
                    _page("maintenance.py")

            with more_col:
                more_pages = (
                            "AI Car Advisor",
                            "EV Explorer",
                            "Fuel & EV Explorer",
                            "Nearby Insights",
                            "Map & Nearby",
                            "About & Contact",
                        )

                if st.button(
                    "More  ⌄" if not st.session_state.get("nd_more_open", False)
                    else "More  ⌃",
                    key="nd_nav_more_toggle",
                    type="primary" if active in more_pages else "secondary",
                    use_container_width=True,
                ):
                    st.session_state["nd_more_open"] = not st.session_state.get(
                        "nd_more_open", False
                    )

        # Custom white dropdown aligned to the right below the More link.
        if st.session_state.get("nd_more_open", False):
            spacer_col, menu_col = st.columns([5, 1.6], gap="small")
            with menu_col:
                with st.container(key="nd_more_menu"):
                    st.markdown("**Explore more**")
                    more_items = [
                        ("✧  AI Car Advisor", "ai_advisor.py"),
                        ("⚡  Fuel & EV Explorer", "ev_analytics.py"),
                        ("◎  Nearby Insights", "map_view.py"),
                    ]
                    for label, page_file in more_items:
                            if st.button(
                                label,
                                key=f"nd_more_{page_file}",
                                use_container_width=True,
                            ):
                                st.session_state["nd_more_open"] = False
                                _page(page_file)

                    if st.button(
                            "ⓘ  About & Contact",
                            key="nd_more_about_contact",
                            use_container_width=True,
                        ):
                            st.session_state["nd_more_open"] = False
                            _page("about_contact.py")

                        # Reserve layout space for the fixed navbar
    st.markdown(
        """
        <div class="nd-nav-spacer" style="height: 145px; width: 100%;"></div>
        """,
        unsafe_allow_html=True
    )

# =========================================================
# HOMEPAGE HERO
# =========================================================



def hero_section():

    BASE_DIR = Path(__file__).resolve().parent.parent
    image_path = BASE_DIR / "hero_suv.jpg"

    if not image_path.exists():
        st.error(f"Image not found: {image_path}")
        return

    image_base64 = base64.b64encode(
        image_path.read_bytes()
    ).decode("utf-8")

    hero_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="UTF-8">

    <style>
        * {{
            box-sizing: border-box;
        }}

        body {{
            margin: 0;
            padding: 0;
            font-family: Arial, sans-serif;
        }}

        .hero {{
            width: 100%;
            height: 510px;
            border-radius: 22px;
            overflow: hidden;
            position: relative;

            background-image:
                linear-gradient(
                    90deg,
                    rgba(5,24,20,0.96) 0%,
                    rgba(5,24,20,0.85) 35%,
                    rgba(5,24,20,0.35) 72%,
                    rgba(5,24,20,0.08) 100%
                ),
                url("data:image/jpeg;base64,{image_base64}");

            background-size: cover;
            background-position: center;
            display: flex;
            align-items: center;
            padding: 55px;
        }}

        .content {{
            width: 58%;
            color: white;
            text-align: left;
        }}

        .eyebrow {{
            color: #B9D9AE;
            font-size: 11px;
            font-weight: bold;
            letter-spacing: 2.5px;
            margin-bottom: 20px;
        }}

        h1 {{
            color: white;
            font-size: 46px;
            line-height: 1.15;
            margin: 0 0 18px;
        }}

        h1 span {{
            display: block;
            color: #A8D5A0;
        }}

        .description {{
            color: #E4EDE7;
            font-size: 14px;
            line-height: 1.8;
            max-width: 490px;
            margin-bottom: 24px;
        }}

        .trust {{
            margin-top: 23px;
            color: #C6DCCB;
            font-size: 10px;
            font-weight: bold;
            letter-spacing: 1px;
        }}

        @media(max-width: 700px) {{
            .hero {{
                height: 510px;
                padding: 25px;
                background-position: 60% center;
            }}

            .content {{
                width: 100%;
            }}

            h1 {{
                font-size: 34px;
            }}

            .description {{
                font-size: 13px;
            }}
        }}
    </style>
    </head>

    <body>
        <div class="hero">
            <div class="content">

                <div class="eyebrow">
                    YOUR NEXT DRIVE STARTS HERE
                </div>

                <h1>
                    Find Your Perfect Car.
                    <span>Know Its True Value.</span>
                </h1>

                <div class="description">
                    Explore quality used cars, discover fair market
                    prices, and make smarter decisions with
                    AI-powered car insights.
                </div>

                <div class="trust">
                    SMARTER DECISIONS &nbsp; • &nbsp;
                    BETTER DRIVES
                </div>

            </div>
        </div>
    </body>
    </html>
    """

    components.html(
        hero_html,
        height=530,
        scrolling=False
    )



def home_search_bar():

    st.markdown("""
    <style>
    div[data-testid="stForm"] {
        background: #ffffff;
        border: 1px solid #e2e9e1;
        border-radius: 15px;
        padding: 12px;
        box-shadow: 0 5px 20px rgba(20,50,40,0.08);
        margin: 12px 0 30px;
    }

    div[data-testid="stForm"] input {
        min-height: 48px;
        border-radius: 10px;
        font-size: 14px;
    }

    div[data-testid="stForm"] button {
        min-height: 48px;
        border-radius: 10px;
        background: #064E43;
        color: white;
        font-weight: 700;
    }
    </style>
    """, unsafe_allow_html=True)

    with st.form("nebula_home_search_form"):

        col1, col2 = st.columns([5, 1])

        with col1:
            search_query = st.text_input(
                "Search cars",
                placeholder="Search by car brand, model or keyword...",
                label_visibility="collapsed",
                key="home_search_input"
            )

        with col2:
            search_button = st.form_submit_button(
                "⌕ Search",
                use_container_width=True
            )

    if search_button:
        st.session_state["home_car_search_query"] = search_query.strip()

    return st.session_state.get("home_car_search_query", "")


def render_brand_section():

    brands = {
        "BMW": "https://cdn.simpleicons.org/bmw",
        "Mercedes-Benz": "https://cdn.simpleicons.org/mercedes",
        "Audi": "https://cdn.simpleicons.org/audi",
        "Toyota": "https://cdn.simpleicons.org/toyota",
        "Hyundai": "https://cdn.simpleicons.org/hyundai",
        "Kia": "https://cdn.simpleicons.org/kia",
        "Volkswagen": "https://cdn.simpleicons.org/volkswagen",
    }

    st.markdown("## Popular Brands")

    cols = st.columns(4)

    for i, (brand, logo) in enumerate(brands.items()):

        with cols[i % 4]:

            st.markdown(
                f"""
                <div style="
                    background:white;
                    border:1px solid #e5e7eb;
                    border-radius:14px;
                    padding:18px 10px;
                    text-align:center;
                    margin-bottom:10px;
                ">
                    <img src="{logo}"
                         style="width:48px;height:48px;
                         object-fit:contain;">
                    <div style="font-weight:700;
                                margin-top:9px;
                                color:#18332E;">
                        {brand}
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )
# =========================================================
# FEATURE CARDS
# =========================================================


def feature_cards(features=None):
    if features is None:
        features = [
            ("price", "Price Prediction",
             "Get estimated vehicle prices using AI."),
            ("compare", "Car Comparison",
             "Compare vehicles and find the right option."),
            ("maintenance", "Car Care & Resale",
            "Explore vehicle maintenance risk and resale insights."),
            ("ev", "EV Insights",
             "Explore electric vehicles and their specifications."),
        ]

    icons = {
        "price": "₹",
        "compare": "⇄",
        "insights": "✦",
        "ev": "⚡",
        "shap": "◈",
        "recommend": "☆",
        "maintenance": "⚙",
    }

    if not features:
        return

    columns = st.columns(
    min(4, len(features)),
    gap="medium"
    )

    for index, feature in enumerate(features):
        key, title, description = feature

        with columns[index % len(columns)]:
            icon = icons.get(str(key).lower(), "✦")

            st.markdown(
                f"""
                <div class="nd-feature-card">
                    <div class="nd-feature-icon">{_esc(icon)}</div>
                    <h3>{_esc(title)}</h3>
                    <p>{_esc(description)}</p>
                </div>
                """,
                unsafe_allow_html=True
            )

# =========================================================
# POPULAR BRANDS — LOGO STICKER CARDS
# =========================================================


def brand_strip(brands=None):
    if brands is None:
        brands = [
            "Maruti Suzuki", "Hyundai", "Tata", "Mahindra",
            "Toyota", "Honda", "BMW", "Mercedes-Benz",
        ]

    brand_logos = {
        "Maruti Suzuki": "https://cdn.simpleicons.org/suzuki",
        "Hyundai": "https://cdn.simpleicons.org/hyundai",
        "Tata": "https://cdn.simpleicons.org/tata",
        "Mahindra": "https://cdn.simpleicons.org/mahindra",
        "Toyota": "https://cdn.simpleicons.org/toyota",
        "Honda": "https://cdn.simpleicons.org/honda",
        "BMW": "https://cdn.simpleicons.org/bmw",
        "Mercedes-Benz": "https://cdn.simpleicons.org/mercedesbenz",
    }

    cards = ""

    for brand in brands:
        name = str(brand[0]) if isinstance(brand, (tuple, list)) else str(brand)
        logo = brand_logos.get(name, "")
        initial = html.escape(name[0].upper())
        safe_name = html.escape(name)

        logo_html = (
            f'<img src="{logo}" alt="{safe_name}" '
            f'onerror="this.style.display=\'none\';'
            f'this.nextElementSibling.style.display=\'flex\';">'
            f'<div class="brand-fallback">{initial}</div>'
            if logo else
            f'<div class="brand-fallback">{initial}</div>'
        )

        cards += f"""
        <div class="brand-card">
            <div class="brand-logo">
                {logo_html}
            </div>
            <div class="brand-name">{safe_name}</div>
            <div class="brand-arrow">↗</div>
        </div>
        """

    brand_page = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <style>
        * {{
            box-sizing: border-box;
        }}

        body {{
            margin: 0;
            padding: 10px 5px 18px;
            font-family: Arial, sans-serif;
            background: transparent;
        }}

        .brand-grid {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 18px;
        }}

        .brand-card {{
            position: relative;
            min-height: 145px;
            padding: 20px 12px 17px;
            background: #ffffff;
            border: 1px solid #e7ece8;
            border-radius: 18px;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 13px;
            box-shadow: 0 5px 18px rgba(20, 55, 43, 0.06);
            transition: all 0.25s ease;
            cursor: pointer;
        }}

        .brand-card:hover {{
            transform: translateY(-6px);
            border-color: #0b7560;
            box-shadow: 0 13px 28px rgba(20, 75, 58, 0.13);
        }}

        .brand-logo {{
            width: 72px;
            height: 72px;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 18px;
            background: #f5f8f5;
            padding: 13px;
        }}

        .brand-logo img {{
            width: 100%;
            height: 100%;
            object-fit: contain;
        }}

        .brand-fallback {{
            display: none;
            width: 100%;
            height: 100%;
            align-items: center;
            justify-content: center;
            font-size: 29px;
            font-weight: 800;
            color: #08745f;
        }}

        .brand-name {{
            font-size: 15px;
            font-weight: 700;
            color: #203b33;
            text-align: center;
        }}

        .brand-arrow {{
            position: absolute;
            top: 12px;
            right: 14px;
            color: #a2b4aa;
            font-size: 16px;
            opacity: 0;
            transition: opacity 0.2s ease;
        }}

        .brand-card:hover .brand-arrow {{
            opacity: 1;
            color: #08745f;
        }}

        @media (max-width: 650px) {{
            .brand-grid {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
                gap: 12px;
            }}

            .brand-card {{
                min-height: 125px;
            }}
        }}
    </style>
    </head>
    <body>
        <div class="brand-grid">
            {cards}
        </div>
    </body>
    </html>
    """

    components.html(brand_page, height=345, scrolling=False)
# =========================================================
# SECTION HEADING
# =========================================================

def mk_heading(title, subtitle="", action=None):
    st.markdown(
        f"""
        <div class="nd-heading">
            <div>
                <h2>{_esc(title)}</h2>
                <p>{_esc(subtitle)}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def panel(title, content=None):
    with st.container(border=True):
        st.markdown(f"### {title}")
        if content:
            st.write(content)



# =========================================================
# CAR IMAGE HELPERS — SAME SYSTEM AS DISCOVER CARS
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CAR_IMAGES_DIR = PROJECT_ROOT / "images" / "cars"
DEFAULT_CAR_IMAGE = CAR_IMAGES_DIR / "default_car.png"

load_dotenv(PROJECT_ROOT / ".env")

UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()


def _norm_car(name):
    return re.sub(
        r"[^a-z0-9]+", "_", str(name).lower()
    ).strip("_")


def _local_car_image_uri(car_name):

    normalized = _norm_car(car_name)

    for extension in (".webp", ".jpg", ".jpeg", ".png"):

        path = CAR_IMAGES_DIR / f"{normalized}{extension}"

        if path.is_file():
            try:
                encoded = base64.b64encode(
                    path.read_bytes()
                ).decode("utf-8")

                mime = {
                    ".webp": "image/webp",
                    ".jpg": "image/jpeg",
                    ".jpeg": "image/jpeg",
                    ".png": "image/png",
                }[extension]

                return f"data:{mime};base64,{encoded}"

            except Exception:
                pass

    return None


@st.cache_data(ttl=3600, show_spinner=False)
def _unsplash_car_image(car_name, access_key):

    if not car_name or not access_key:
        return None

    for query in (f"{car_name} car", f"{car_name} automobile"):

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

            words = set(re.findall(r"[a-z0-9]+", car_name.lower()))
            words -= {
                "car", "cars", "automobile",
                "vehicle", "used", "new"
            }

            def match_score(photo):
                meta = " ".join([
                    str(photo.get("alt_description") or ""),
                    str(photo.get("description") or ""),
                ]).lower()

                return sum(
                    1 for word in words
                    if re.search(rf"\b{re.escape(word)}\b", meta)
                )

            best = max(results, key=match_score)

            return (
                best.get("urls", {}).get("regular")
                or best.get("urls", {}).get("small")
            )

        except (requests.RequestException, ValueError, TypeError):
            continue

    return None


def car_image_html(car_name):

    # 1. Local image
    image_uri = _local_car_image_uri(car_name)

    # 2. Unsplash API
    if not image_uri:
        image_uri = _unsplash_car_image(
            str(car_name),
            UNSPLASH_ACCESS_KEY
        )

    # 3. Default local image
    if not image_uri and DEFAULT_CAR_IMAGE.is_file():
        try:
            encoded = base64.b64encode(
                DEFAULT_CAR_IMAGE.read_bytes()
            ).decode("utf-8")

            image_uri = f"data:image/png;base64,{encoded}"

        except Exception:
            pass

    # 4. Render image or placeholder
    if image_uri:
        return (
            f'<img class="nd-car-image" '
            f'src="{image_uri}" '
            f'alt="{_esc(car_name)}" loading="lazy">'
        )

    return """
    <div class="nd-car-image nd-no-image">
        🚘
    </div>
    """

# =========================================================
# VEHICLE CARD
# =========================================================


def vehicle_card_html(car, price=None, specs=None, city=""):

    if isinstance(car, pd.Series):
        car = car.to_dict()

    if isinstance(car, dict):
        name = car.get("car_name", car.get("name", "Used Car"))
        price = car.get("price", car.get("selling_price", price))

        specs = [
            car.get("year", ""),
            car.get("fuel_type", ""),
            car.get("transmission", ""),
        ]

        city = car.get("city", city)

    else:
        name = str(car)

    specs = specs or []

    spec_html = " &nbsp; • &nbsp; ".join(
        _esc(value) for value in specs if value
    )

    image_html = car_image_html(name)

    return textwrap.dedent(f"""
    <div class="nd-car-card">
        {image_html}
        <div class="nd-car-body">
            <div class="nd-tag">PRE-OWNED VEHICLE</div>
            <div class="nd-car-title">{_esc(name)}</div>
            <div class="nd-car-meta">{spec_html}</div>
            <div class="nd-car-price">{_esc(price or "Price unavailable")}</div>
            <div class="nd-car-meta">{_esc(city)}</div>
        </div>
    </div>
    """).strip()

# =========================================================
# WHY AI-AUTOINSIGHT
# =========================================================

def why_cards(cards=None):
    if cards is None:
        cards = [
            ("price", "Data-driven pricing",
             "Make better buying decisions with estimated market values."),
            ("insights", "Intelligent discovery",
             "Explore cars using meaningful vehicle information."),
            ("browse", "Transparent insights",
             "Understand the factors that influence vehicle value."),
        ]

    if not cards:
        return

    columns = st.columns(min(4, len(cards)))

    for index, card in enumerate(cards):
        key, title, description = card

        with columns[index % len(columns)]:
            st.markdown(
                f"""
                <div class="nd-feature-card">
                    <div class="nd-feature-icon">
                        {_esc(str(key).upper()[:2])}
                    </div>
                    <h3>{_esc(title)}</h3>
                    <p>{_esc(description)}</p>
                </div>
                """,
                unsafe_allow_html=True
            )


# =========================================================
# FRONTEND ENHANCEMENT
# =========================================================

def enhance_frontend():
    inject_theme()
    inject_market_css()


# =========================================================
# HOMEPAGE — LOAD EXISTING USED CAR DATA
# =========================================================

def load_home_cars():
    possible_paths = [
        Path("data/cleaned/used_cars_cleaned.csv"),
        Path("data/used_cars_cleaned.csv"),
    ]

    for path in possible_paths:
        if path.exists():
            try:
                return pd.read_csv(path)
            except Exception as error:
                st.error(f"Unable to load car listings: {error}")
                return pd.DataFrame()

    return pd.DataFrame()


def _find_column(df, possible_names):
    if df is None or df.empty:
        return None

    lookup = {str(col).lower().strip(): col for col in df.columns}

    for name in possible_names:
        if name.lower().strip() in lookup:
            return lookup[name.lower().strip()]

    return None


def _prepare_home_cars(df):
    if df is None or df.empty:
        return pd.DataFrame()

    name_col = _find_column(
        df, ["car_name", "name", "model", "full_name"]
    )

    price_col = _find_column(
        df, ["price", "selling_price", "listed_price"]
    )

    if name_col is None or price_col is None:
        return pd.DataFrame()

    result = df.copy()

    result["_home_name"] = result[name_col].fillna("Used Car").astype(str)
    result["_home_price"] = pd.to_numeric(
        result[price_col], errors="coerce"
    )

    year_col = _find_column(
        result, ["year", "model_year", "manufacturing_year"]
    )
    fuel_col = _find_column(result, ["fuel_type", "fuel"])
    transmission_col = _find_column(
        result, ["transmission", "gear_type"]
    )

    result["_home_year"] = (
        result[year_col].fillna("").astype(str)
        if year_col else ""
    )

    result["_home_fuel"] = (
        result[fuel_col].fillna("").astype(str)
        if fuel_col else ""
    )

    result["_home_transmission"] = (
        result[transmission_col].fillna("").astype(str)
        if transmission_col else ""
    )

    result = result.dropna(subset=["_home_price"])
    result = result[result["_home_price"] > 0]

    return result


# =========================================================
# REAL CAR LISTING SECTION
# =========================================================

def featured_cars(df=None, limit=4):
    if df is None:
        df = load_home_cars()

    cars = _prepare_home_cars(df)

    if cars.empty:
        empty_state(
            "Cars are temporarily unavailable",
            "Please check the car data file and try again."
        )
        return

    cars = cars.head(limit)

    columns = st.columns(min(limit, len(cars)))

    for column, (_, car) in zip(columns, cars.iterrows()):
        with column:
            car_data = {
                "car_name": car["_home_name"],
                "price": car["_home_price"],
                "year": car["_home_year"],
                "fuel_type": car["_home_fuel"],
                "transmission": car["_home_transmission"],
            }

            st.markdown(
                vehicle_card_html(car_data),
                unsafe_allow_html=True
            )


# =========================================================
# HOMEPAGE SEARCH SECTION
# =========================================================

def home_search_section(df=None):
    if df is None:
        df = load_home_cars()

    cars = _prepare_home_cars(df)

    section(
        "Find your perfect car",
        "Start exploring vehicles based on your preferences."
    )

    if cars.empty:
        st.info("Car search will be available when the vehicle data loads.")
        return

    name_options = sorted(cars["_home_name"].dropna().unique().tolist())

    col1, col2, col3 = st.columns([2, 1, 1])

    with col1:
        selected_name = st.selectbox(
            "Car model",
            ["All Cars"] + name_options,
            key="home_model_filter"
        )

    with col2:
        min_price = float(cars["_home_price"].min())
        max_price = float(cars["_home_price"].max())

        price_options = [
            "Any Budget",
            "Under ₹5 Lakh",
            "₹5–10 Lakh",
            "₹10–20 Lakh",
            "Above ₹20 Lakh",
        ]

        selected_budget = st.selectbox(
            "Budget",
            price_options,
            key="home_budget"
        )

    with col3:
        fuel_options = [
            "All Fuel Types"
        ] + sorted([
            str(x) for x in cars["_home_fuel"].unique()
            if str(x).strip()
        ])

        selected_fuel = st.selectbox(
            "Fuel Type",
            fuel_options,
            key="home_fuel"
        )

    filtered = cars.copy()

    if selected_name != "All Cars":
        filtered = filtered[
            filtered["_home_name"] == selected_name
        ]

    if selected_fuel != "All Fuel Types":
        filtered = filtered[
            filtered["_home_fuel"] == selected_fuel
        ]

    if selected_budget == "Under ₹5 Lakh":
        filtered = filtered[filtered["_home_price"] < 500000]

    elif selected_budget == "₹5–10 Lakh":
        filtered = filtered[
            (filtered["_home_price"] >= 500000)
            & (filtered["_home_price"] <= 1000000)
        ]

    elif selected_budget == "₹10–20 Lakh":
        filtered = filtered[
            (filtered["_home_price"] > 1000000)
            & (filtered["_home_price"] <= 2000000)
        ]

    elif selected_budget == "Above ₹20 Lakh":
        filtered = filtered[filtered["_home_price"] > 2000000]

    st.caption(f"{len(filtered):,} matching vehicles found")

    if filtered.empty:
        empty_state(
            "No matching vehicles",
            "Try changing your model, budget or fuel type."
        )
        return

    if st.button("Explore matching cars", key="home_search_button"):
        st.session_state["home_search_results"] = filtered.index.tolist()
        _page("discover_cars.py")

# =========================================================
# HOMEPAGE CALL TO ACTION
# =========================================================

def home_cta():
    st.markdown(
        """
        <div style="
            background:var(--nd-primary);
            border-radius:18px;
            padding:35px;
            color:white;
            margin-top:35px;
        ">
            <div style="
                color:#C4E4D5;
                font-size:11px;
                font-weight:800;
                letter-spacing:2px;
            ">
                MAKE YOUR NEXT MOVE SMARTER
            </div>

            <h2 style="color:white;margin-top:12px;">
                Know the value before you decide.
            </h2>

            <p style="color:#E0EEE6;max-width:600px;">
                Use AI-powered car price predictions to understand
                vehicle value and make more confident decisions.
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    col1, col2 = st.columns([1.5, 5])

    with col1:
        if st.button("Check Car Price", key="home_cta_price"):
            _page("price_prediction.py")


# =========================================================
# COMPLETE HOMEPAGE
# =========================================================


def render_homepage(df=None):

    inject_theme()
    inject_market_css()

    if df is None:
        df = load_home_cars()

    top_nav(active="Home")

    # Hero image
    hero_section()

    # Search bar
    search_query = home_search_bar()

    # Search results
    if search_query:

        if df is not None and not df.empty:

            search_columns = df.select_dtypes(
                include=["object", "string", "category"]
            ).columns

            if len(search_columns) > 0:

                search_mask = (
                    df[search_columns]
                    .fillna("")
                    .astype(str)
                    .apply(
                        lambda column: column.str.contains(
                            search_query,
                            case=False,
                            regex=False
                        )
                    )
                    .any(axis=1)
                )

                search_results = df[search_mask]

            else:
                search_results = pd.DataFrame()

        else:
            search_results = pd.DataFrame()

        mk_heading(
            "Your Search Results",
            f"Cars matching '{search_query}'"
        )

        if not search_results.empty:
            featured_cars(search_results, limit=8)

        else:
            st.info(
                f"No cars found for '{search_query}'. "
                "Try another brand or model."
            )

        if st.button("Clear Search", key="clear_home_search"):
            st.session_state["home_search_input"] = ""
            st.session_state["home_car_search_query"] = ""
            st.rerun()

    # Popular brands
    section(
        "Explore Popular Brands",
        "Find your perfect car from leading automobile brands."
    )

    brand_strip()

    # Features
    section(
        "Everything you need for a smarter drive",
        "Discover smarter ways to buy and own your car."
    )

    feature_cards()

    # Home search section
    home_search_section(df)

    # Featured cars
    mk_heading(
        "Featured used cars",
        "Explore vehicles from our available car records."
    )

    featured_cars(df, limit=4)

    if st.button("View All Used Cars", key="home_all_cars"):
        _page("discover_cars.py")

    # Why choose us
    mk_heading(
        "Why choose AI-AutoInsight?",
        "Make informed decisions at every step of your car journey."
    )

    why_cards()

    home_cta()

    # Space between page content and footer
    st.markdown(
    """
    <div style="height: 10px; width: 100%;"></div>
    """,
    unsafe_allow_html=True
)



    

# Compatibility alias for pages that use the older name.
# def home_page(df=None):
#     render_homepage(df)