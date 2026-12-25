"""
Shared visual language for the AI-AutoInsight auth pages.
Dark navy/graphite base, electric-blue/cyan glow accents, glassmorphism cards.
"""

BASE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&display=swap');

:root {
    --bg-0: #05080f;
    --bg-1: #0a1128;
    --bg-2: #0d1b2a;
    --accent: #00d4ff;
    --accent-2: #4f8cff;
    --glass: rgba(255, 255, 255, 0.045);
    --glass-border: rgba(0, 212, 255, 0.16);
    --text-hi: #eaf6ff;
    --text-lo: #86a0bf;
}

#MainMenu, footer, header, [data-testid="stToolbar"] {visibility: hidden; height: 0;}
.block-container {padding-top: 2rem; padding-bottom: 2rem; max-width: 1200px;}

html, body, .stApp {
    font-family: 'Inter', -apple-system, sans-serif;
    background: radial-gradient(ellipse at 20% -10%, var(--bg-2) 0%, var(--bg-0) 55%), var(--bg-0);
    color: var(--text-hi);
}

/* ---- animated background orbs ---- */
.orb-field {
    position: fixed;
    inset: 0;
    overflow: hidden;
    z-index: 0;
    pointer-events: none;
}
.orb {
    position: absolute;
    border-radius: 50%;
    filter: blur(70px);
    opacity: 0.35;
    animation: drift 16s ease-in-out infinite;
}
.orb-a { width: 420px; height: 420px; top: -120px; left: -100px;
    background: radial-gradient(circle, var(--accent) 0%, transparent 70%); animation-delay: 0s; }
.orb-b { width: 380px; height: 380px; bottom: -140px; right: -80px;
    background: radial-gradient(circle, var(--accent-2) 0%, transparent 70%); animation-delay: -6s; }
.orb-c { width: 260px; height: 260px; top: 40%; right: 18%;
    background: radial-gradient(circle, #6d8bff 0%, transparent 70%); animation-delay: -11s; opacity: 0.22; }

@keyframes drift {
    0%, 100% { transform: translate(0, 0) scale(1); }
    50% { transform: translate(30px, -25px) scale(1.08); }
}

/* ---- headline / branding ---- */
.brand-mark {
    display: inline-flex; align-items: center; gap: 0.55rem;
    font-family: 'Space Grotesk', sans-serif;
    font-size: 1.05rem; font-weight: 600; letter-spacing: 0.01em;
    color: var(--text-hi); opacity: 0.9; margin-bottom: 2.2rem;
}
.brand-mark .dot { width: 8px; height: 8px; border-radius: 50%;
    background: var(--accent); box-shadow: 0 0 14px 3px var(--accent); }

.hero-title {
    font-family: 'Space Grotesk', sans-serif;
    font-size: 2.7rem; line-height: 1.12; font-weight: 700;
    color: var(--text-hi); margin-bottom: 1rem; letter-spacing: -0.01em;
}
.hero-title .grad {
    background: linear-gradient(100deg, var(--accent) 0%, var(--accent-2) 100%);
    -webkit-background-clip: text; background-clip: text; color: transparent;
}
.hero-copy {
    font-size: 1.02rem; line-height: 1.65; color: var(--text-lo);
    max-width: 480px; margin-bottom: 2.4rem;
}

/* ---- feature grid ---- */
.feature-grid {
    display: grid; grid-template-columns: 1fr 1fr; gap: 0.9rem;
    max-width: 520px;
}
.feature-card {
    background: var(--glass);
    border: 1px solid rgba(255,255,255,0.07);
    border-radius: 14px;
    padding: 1.05rem 1.1rem;
    transition: transform 0.25s ease, border-color 0.25s ease, background 0.25s ease;
}
.feature-card:hover {
    transform: translateY(-3px);
    border-color: var(--glass-border);
    background: rgba(0, 212, 255, 0.05);
}
.feature-card svg { color: var(--accent); margin-bottom: 0.55rem; }
.feature-card .f-title {
    font-weight: 600; font-size: 0.92rem; color: var(--text-hi); margin-bottom: 0.2rem;
}
.feature-card .f-sub {
    font-size: 0.78rem; color: var(--text-lo); line-height: 1.4;
}

/* ---- glass auth card ---- */
.auth-card-wrap { position: relative; z-index: 1; animation: cardIn 0.6s cubic-bezier(.2,.8,.2,1); }
@keyframes cardIn {
    from { opacity: 0; transform: translateY(18px) scale(0.98); }
    to { opacity: 1; transform: translateY(0) scale(1); }
}
.auth-card {
    background: linear-gradient(180deg, rgba(255,255,255,0.055), rgba(255,255,255,0.025));
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid var(--glass-border);
    border-radius: 22px;
    padding: 2.4rem 2.3rem 1.6rem 2.3rem;
    box-shadow: 0 0 0 1px rgba(0,212,255,0.03), 0 20px 60px rgba(0,0,0,0.55), 0 0 40px rgba(0,212,255,0.06);
    margin-top: 0.4rem;
}
.auth-heading {
    font-family: 'Space Grotesk', sans-serif; font-size: 1.55rem; font-weight: 700;
    color: var(--text-hi); margin-bottom: 0.3rem;
}
.auth-sub { font-size: 0.88rem; color: var(--text-lo); margin-bottom: 1.7rem; }

/* ---- inputs ---- */
div[data-testid="stTextInput"] label {
    color: var(--text-lo) !important; font-size: 0.8rem !important; font-weight: 500 !important;
    text-transform: none; margin-bottom: 0.15rem;
}
div[data-testid="stTextInput"] input {
    background-color: rgba(255,255,255,0.035) !important;
    color: var(--text-hi) !important;
    border: 1px solid rgba(255,255,255,0.1) !important;
    border-radius: 11px !important;
    padding: 0.65rem 0.85rem !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}
div[data-testid="stTextInput"] input:focus {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 3px rgba(0,212,255,0.16) !important;
    outline: none !important;
}

/* ---- buttons ---- */
.stButton > button {
    width: 100%; border: none; border-radius: 11px;
    padding: 0.72rem 0; font-weight: 600; font-size: 0.94rem;
    transition: transform 0.18s ease, box-shadow 0.18s ease, opacity 0.18s ease;
}
.stButton > button:active { transform: translateY(0); }

div[data-testid="stButton"]:has(button[kind="primary"]) button,
.stButton > button[kind="primary"] {
    background: linear-gradient(100deg, var(--accent) 0%, var(--accent-2) 100%);
    color: #04121c;
}
.stButton > button[kind="primary"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 28px rgba(0, 212, 255, 0.32);
}

.stButton > button[kind="secondary"] {
    background: rgba(255,255,255,0.04);
    color: var(--text-hi);
    border: 1px solid rgba(255,255,255,0.12) !important;
}
.stButton > button[kind="secondary"]:hover {
    transform: translateY(-2px);
    border-color: var(--glass-border) !important;
    background: rgba(0,212,255,0.06);
}

.auth-foot { text-align: center; color: var(--text-lo); font-size: 0.83rem; margin: 1.1rem 0 0.3rem; }

/* ---- responsive ---- */
@media (max-width: 900px) {
    .hero-title { font-size: 2.1rem; }
    .feature-grid { grid-template-columns: 1fr 1fr; }
    .auth-card { padding: 1.8rem 1.5rem 1.3rem; }
}
</style>

<div class="orb-field">
    <div class="orb orb-a"></div>
    <div class="orb orb-b"></div>
    <div class="orb orb-c"></div>
</div>
"""

BRAND_MARK = """
<div class="brand-mark"><span class="dot"></span>AI-AutoInsight</div>
"""

_ICONS = {
    "price": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12l6.5-6.5a2 2 0 0 1 1.42-.6L18 5a2 2 0 0 1 2 2l.1 7.08a2 2 0 0 1-.6 1.42L13 22z"/><circle cx="14.5" cy="9.5" r="1.5"/></svg>""",
    "brain": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9.5 2a3 3 0 0 0-3 3v.2A3 3 0 0 0 5 10.5a3.5 3.5 0 0 0 1 6.6 3 3 0 0 0 3 2.9 3 3 0 0 0 3-3V5a3 3 0 0 0-2.5-3z"/><path d="M14.5 2a3 3 0 0 1 3 3v.2A3 3 0 0 1 19 10.5a3.5 3.5 0 0 1-1 6.6 3 3 0 0 1-3 2.9 3 3 0 0 1-3-3V5a3 3 0 0 1 2.5-3z"/></svg>""",
    "deal": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M8 12h.01M12 12h.01M16 12h.01"/><path d="M21 12c0 4.4-4 8-9 8-1.3 0-2.5-.2-3.6-.6L3 21l1.7-4.2C3.6 15.4 3 13.8 3 12c0-4.4 4-8 9-8s9 3.6 9 8z"/></svg>""",
    "explain": """<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.2 2.4c-.7.25-1.2.9-1.2 1.6v.3"/><path d="M12 17h.01"/></svg>""",
}

FEATURES = [
    ("price", "Smart Price Prediction", "Fair-market pricing from live listing data."),
    ("brain", "Intelligent Recommendations", "Cars matched to your budget and needs."),
    ("deal", "Car Deal Analysis", "Instantly see if a listing is a good deal."),
    ("explain", "Explainable AI Insights", "Understand exactly why a price makes sense."),
]


def render_background():
    import streamlit as st
    st.markdown(BASE_CSS, unsafe_allow_html=True)


def render_brand_panel(headline_html: str, copy: str):
    """Left-column branding block: mark, headline, copy, feature grid."""
    import streamlit as st
    cards = "".join(
        f'<div class="feature-card">{_ICONS[key]}'
        f'<div class="f-title">{title}</div>'
        f'<div class="f-sub">{sub}</div>'
        f'</div>'
        for key, title, sub in FEATURES
    )
    html = (
        BRAND_MARK
        + f'<div class="hero-title">{headline_html}</div>'
        + f'<div class="hero-copy">{copy}</div>'
        + f'<div class="feature-grid">{cards}</div>'
    )
    st.markdown(html, unsafe_allow_html=True)