"""Shared look for the Login and Register pages (split-screen, emerald + ivory).

Public API kept from the previous version so existing pages keep working:
    LOGO, inject_auth_css(), live_stats(), render_brand_panel()
New helpers:
    auth_logo()          small logo mark for the form card
    back_to_home_link()  "← Back to home" button (uses the normal Streamlit page switch)

Nothing here touches authentication, MongoDB or sessions - styling and layout only.
The hero photo is taken from the same places the home page uses
(assets/hero_suv.jpg, project root, ...). If no photo is found the panel is a plain
deep-green gradient - no placeholder picture is invented.
"""
import base64
import io
from pathlib import Path

import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PHOTO_NAMES = ("hero_suv.jpg", "hero_suv.jpeg", "hero_suv.png", "hero_suv.webp")
PHOTO_FOLDERS = (
    PROJECT_ROOT / "assets" / "images" / "auth",
    PROJECT_ROOT / "assets",
    PROJECT_ROOT,
)
LOGO_FILES = (
    PROJECT_ROOT / "assets" / "logo" / "ai_autoinsight_icon.png",
    PROJECT_ROOT / "assets" / "logo" / "ai_autoinsight_icon.jpg",
    PROJECT_ROOT / "assets" / "logo" / "ai_autoinsight_icon.jpeg",
)

# ---------------------------------------------------------------------------
# Logo (inline SVG fallback; the project's own icon file is used when present)
# ---------------------------------------------------------------------------
LOGO = (
    '<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#ffffff" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" '
    'xmlns="http://www.w3.org/2000/svg">'
    '<path d="M3 15l1.8-5A2 2 0 016.7 8.7h10.6a2 2 0 011.9 1.3L21 15v3H3z"/>'
    '<circle cx="7.5" cy="18" r="1.6" fill="#ffffff"/>'
    '<circle cx="16.5" cy="18" r="1.6" fill="#ffffff"/><path d="M3 15h18"/></svg>'
)


@st.cache_resource(show_spinner=False)
def _logo_uri():
    for path in LOGO_FILES:
        if path.is_file():
            mime = "png" if path.suffix.lower() == ".png" else "jpeg"
            return f"data:image/{mime};base64," + base64.b64encode(path.read_bytes()).decode()
    return None


def auth_logo():
    """Logo mark: the project's icon file if it exists, otherwise the SVG car mark."""
    uri = _logo_uri()
    inner = f'<img src="{uri}" alt="AI-AutoInsight">' if uri else LOGO
    return f'<div class="aa-logo">{inner}</div>'


# ---------------------------------------------------------------------------
# Hero photo -> optimised data URI (cached, so the file is read once)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def _photo_uri():
    photo = None
    for folder in PHOTO_FOLDERS:
        for name in PHOTO_NAMES:
            if (folder / name).is_file():
                photo = folder / name
                break
        if photo:
            break
    if photo is None:
        return None
    try:  # shrink to a web-friendly size when Pillow is available
        from PIL import Image
        with Image.open(photo) as img:
            img = img.convert("RGB")
            img.thumbnail((1500, 1500))
            buffer = io.BytesIO()
            img.save(buffer, "JPEG", quality=80, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
    except Exception:
        mime = "png" if photo.suffix.lower() == ".png" else "jpeg"
        return f"data:image/{mime};base64," + base64.b64encode(photo.read_bytes()).decode()


AUTH_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');
:root { --a-deep:#064E43; --a-teal:#073B37; --a-emerald:#087A65; --a-ivory:#F7F7EF;
        --a-text:#18332E; --a-muted:#71817A; --a-border:#E5E9DF; }

#MainMenu, header, footer, [data-testid="stToolbar"], [data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] { display:none !important; }

.stApp { background:var(--a-ivory); font-family:'Inter','Segoe UI',sans-serif; color:var(--a-text); }
.block-container { max-width:1320px !important; padding:28px 36px 30px !important; }
h1,h2,h3 { font-family:'Manrope','Inter',sans-serif; }

/* ---------- left: photo panel ---------- */
.auth-hero {
    position:relative;
    overflow:hidden;
    border-radius:24px;
    width:100%;
    height:740px;
    min-height:740px;
    box-sizing:border-box;
    padding:38px 42px;
    display:flex;
    flex-direction:column;
    justify-content:space-between;
    color:#fff;
    background-color:var(--a-teal);
    background-size:cover;
    background-position:82% center;
    box-shadow:0 22px 50px rgba(6,78,67,.22);
}
  
.auth-hero::before { content:""; position:absolute; inset:0; z-index:0;
  background:linear-gradient(90deg,rgba(6,78,67,.94) 0%,rgba(6,78,67,.78) 38%,rgba(6,78,67,.18) 72%,rgba(6,78,67,0) 100%),
             linear-gradient(0deg,rgba(7,59,55,.85) 0%,rgba(7,59,55,0) 38%); }
.auth-hero > * { position:relative; z-index:1; }
.ah-brand { display:flex; align-items:center; gap:12px; }
.aa-logo { width:44px; height:44px; border-radius:13px; background:var(--a-emerald); display:grid; place-items:center; flex:0 0 auto; overflow:hidden; }
.aa-logo img { width:100%; height:100%; object-fit:cover; }
.ah-name { font-family:'Manrope',sans-serif; font-weight:800; font-size:22px; letter-spacing:-.5px; }
.ah-badge { display:inline-block; padding:6px 16px; border-radius:999px; font-size:12.5px; font-weight:700;
  background:rgba(255,255,255,.14); border:1px solid rgba(255,255,255,.3); margin-bottom:20px; }
.ah-title { font-family:'Manrope',sans-serif; font-weight:800; font-size:clamp(34px,3.6vw,52px); line-height:1.1;
  letter-spacing:-1.4px; max-width:520px; margin-bottom:16px; }
.hero-gradient { color:#9FE3CC; }
.ah-copy { font-size:15.5px; line-height:1.7; color:rgba(255,255,255,.9); max-width:470px; margin-bottom:24px; }
.ah-copy strong { color:#fff; }
.ah-points { list-style:none; margin:0; padding:0; display:grid; gap:11px; max-width:420px; }
.ah-points li { display:flex; align-items:center; gap:12px; font-size:14px; font-weight:600; }
.ah-ico { width:34px; height:34px; border-radius:10px; background:rgba(255,255,255,.14); display:grid; place-items:center; flex:0 0 auto; }
.ah-stats { display:flex; gap:12px; flex-wrap:wrap; }
.ah-stat { background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.22); backdrop-filter:blur(6px);
  border-radius:14px; padding:12px 18px; min-width:112px; }
.ah-stat b { display:block; font-family:'Manrope',sans-serif; font-size:21px; font-weight:800; }
.ah-stat span { font-size:11.5px; color:rgba(255,255,255,.8); }

/* ---------- right: form card ---------- */
.st-key-auth_card {
    background:#fff;
    border:1px solid var(--a-border);
    border-radius:24px;
    padding:24px 32px 18px;
    box-shadow:0 18px 44px rgba(6,78,67,.10);

    width:100%;
    max-width:520px;
    height:740px;
    min-height:740px;
    box-sizing:border-box;
    margin:0 auto;

    display:flex;
    flex-direction:column;
}
.login-logo { display:none; }
.login-title { font-family:'Manrope',sans-serif; font-size:30px; font-weight:800; letter-spacing:-.8px; color:var(--a-text); margin:6px 0 6px; }
.login-subtitle { color:var(--a-muted); font-size:14px; line-height:1.6; margin-bottom:20px; }
.aa-staff-note { background:#EEF2E8; border:1px solid var(--a-border); border-radius:12px; padding:10px 14px;
  font-size:13px; color:var(--a-deep); font-weight:600; margin-bottom:14px; }
.aa-hint { color:var(--a-muted); font-size:12px; margin:-6px 0 8px; }

.st-key-auth_card label p, .st-key-auth_card label { color:var(--a-text) !important; font-size:13px !important; font-weight:600 !important; }
/* Text boxes: always a light box with dark text, even when Streamlit / the browser is in dark mode */
.stApp, .st-key-auth_card { color-scheme:light; }
.st-key-auth_card [data-testid="stTextInput"], .st-key-auth_card [data-testid="stTextInputRootElement"],
.st-key-auth_card div[data-baseweb="input"], .st-key-auth_card div[data-baseweb="base-input"] {
  background:#FFFFFF !important; background-color:#FFFFFF !important; }
.st-key-auth_card div[data-baseweb="input"] { border:1px solid var(--a-border) !important; border-radius:12px !important; min-height:48px; transition:.2s; overflow:hidden; }
.st-key-auth_card div[data-baseweb="base-input"] { border:0 !important; border-radius:12px !important; }
.st-key-auth_card div[data-baseweb="input"]:focus-within { border-color:var(--a-emerald) !important; box-shadow:0 0 0 3px rgba(8,122,101,.15) !important; }
.st-key-auth_card input, .st-key-auth_card textarea {
  color:#18332E !important; -webkit-text-fill-color:#18332E !important; caret-color:#087A65 !important;
  background:#FFFFFF !important; background-color:#FFFFFF !important; }
.st-key-auth_card input::placeholder { color:#9AA9A2 !important; -webkit-text-fill-color:#9AA9A2 !important; opacity:1 !important; }
.st-key-auth_card input:-webkit-autofill, .st-key-auth_card input:-webkit-autofill:focus {
  -webkit-box-shadow:0 0 0 1000px #FFFFFF inset !important; -webkit-text-fill-color:#18332E !important; }
/* show/hide-password eye button */
.st-key-auth_card div[data-baseweb="input"] button { background:#FFFFFF !important; border:0 !important; min-height:0 !important; box-shadow:none !important; }
.st-key-auth_card div[data-baseweb="input"] button svg { fill:#71817A !important; color:#71817A !important; }

.st-key-auth_card button { border-radius:12px !important; min-height:48px; font-weight:700 !important; transition:.2s !important; }
.st-key-auth_card button p { font-weight:700 !important; font-size:15px !important; }
.st-key-auth_card button[kind="primary"], .st-key-auth_card button[kind="primaryFormSubmit"],
.st-key-auth_card [data-testid="stBaseButton-primary"], .st-key-auth_card [data-testid="stBaseButton-primaryFormSubmit"] {
  background:var(--a-deep) !important; border:1px solid var(--a-deep) !important; color:#fff !important; box-shadow:0 10px 24px rgba(6,78,67,.22); }
.st-key-auth_card button[kind="primary"] p, .st-key-auth_card button[kind="primaryFormSubmit"] p,
.st-key-auth_card [data-testid="stBaseButton-primary"] p, .st-key-auth_card [data-testid="stBaseButton-primaryFormSubmit"] p { color:#fff !important; }
.st-key-auth_card button[kind="primary"]:hover, .st-key-auth_card button[kind="primaryFormSubmit"]:hover,
.st-key-auth_card [data-testid="stBaseButton-primary"]:hover, .st-key-auth_card [data-testid="stBaseButton-primaryFormSubmit"]:hover {
  background:var(--a-teal) !important; transform:translateY(-1px); }
.st-key-auth_card button[kind="secondary"], .st-key-auth_card [data-testid="stBaseButton-secondary"] {
  background:#fff !important; border:1.5px solid var(--a-deep) !important; color:var(--a-deep) !important; }
.st-key-auth_card button[kind="secondary"] p, .st-key-auth_card [data-testid="stBaseButton-secondary"] p { color:var(--a-deep) !important; }
.st-key-auth_card button[kind="secondary"]:hover { background:#EEF2E8 !important; }
/* small text-style links (Back to home / Staff sign-in / Back to customer sign-in) */
.st-key-auth_card .st-key-auth_back button, .st-key-auth_card .st-key-auth_staff button, .st-key-auth_card .st-key-auth_customer button,
.st-key-auth_card .st-key-auth_back [data-testid^="stBaseButton"], .st-key-auth_card .st-key-auth_staff [data-testid^="stBaseButton"],
.st-key-auth_card .st-key-auth_customer [data-testid^="stBaseButton"] {
  background:transparent !important; border:0 !important; box-shadow:none !important; min-height:0 !important; padding:4px 0 !important; justify-content:flex-start; width:auto; }
.st-key-auth_card .st-key-auth_back button p, .st-key-auth_card .st-key-auth_staff button p, .st-key-auth_card .st-key-auth_customer button p {
  color:var(--a-emerald) !important; font-size:13px !important; font-weight:700 !important; }
.st-key-auth_card .st-key-auth_back button:hover p, .st-key-auth_card .st-key-auth_staff button:hover p, .st-key-auth_card .st-key-auth_customer button:hover p { text-decoration:underline; }
.st-key-auth_card .st-key-auth_staff { margin-top:6px; }
.st-key-auth_card .st-key-auth_staff button { justify-content:center; width:100%; }

.divider { display:flex; align-items:center; gap:12px; margin:20px 0 12px; color:var(--a-muted); font-size:11px; }
.divider-line { flex:1; height:1px; background:var(--a-border); }
.register-text { text-align:center; color:var(--a-muted); font-size:13px; margin-bottom:10px; }
.security { text-align:center; color:var(--a-muted); font-size:11.5px; margin-top:14px; }

/* Compact registration card spacing */
.st-key-auth_card .login-subtitle {
    margin-bottom:12px;
}

.st-key-auth_card [data-testid="stTextInput"] {
    margin-bottom:5px;
}

.st-key-auth_card .divider {
    margin:12px 0 8px;
}

.st-key-auth_card .security {
    margin-top:8px;
}

@media (max-width:1000px) {
    .auth-hero {
        min-height:auto;
        height:auto;
        padding:28px 26px;
        gap:26px;
    }

    .ah-points,
    .ah-stats {
        display:none;
    }

    .st-key-auth_card {
        min-height:auto;
        height:auto;
        padding:26px 22px 20px;
    }
}
@media (max-width:700px) { .block-container { padding:14px 14px 20px !important; } .ah-copy { display:none; } .ah-title { font-size:32px; } }
@media (prefers-reduced-motion:reduce) { .st-key-auth_card button { transition:none !important; } }

/* =========================================
   AUTH PAGE - MATCHED PANEL DIMENSIONS
========================================= */

@media (min-width:1001px) {

    [data-testid="stHorizontalBlock"] {
        align-items:stretch !important;
    }

    [data-testid="column"] {
        min-width:0 !important;
    }

    .auth-hero {
        width:100% !important;
        height:740px !important;
        min-height:740px !important;
    }

    .st-key-auth_card {
        width:100% !important;
        height:740px !important;
        min-height:740px !important;
        max-width:none !important;
        margin:0 !important;
    }
}

@media (max-width:1000px) {
    .auth-hero,
    .st-key-auth_card {
        height:auto !important;
        min-height:0 !important;
    }
}

/* Responsive layout */
@media (max-width:1000px) {
    .auth-hero,
    .st-key-auth_card {
        min-height:auto;
        height:auto;
    }
}
/* ==========================================
   REGISTRATION CARD - DOCUMENTATION LAYOUT
========================================== */

@media (min-width:1001px) {

    .st-key-auth_card {
        height:740px !important;
        min-height:740px !important;
        max-height:740px !important;
        overflow:hidden !important;
    }

    /* Reduce Streamlit vertical gaps */
    .st-key-auth_card [data-testid="stVerticalBlock"] {
        gap:0.45rem !important;
    }

    /* Back to home */
    .st-key-auth_card .st-key-auth_back {
        margin-bottom:8px;
    }

    /* Title and subtitle */
    .st-key-auth_card .login-title {
        margin-top:4px;
        margin-bottom:4px;
    }

    .st-key-auth_card .login-subtitle {
        margin-bottom:10px;
    }

    /* Registration section headings */
    .st-key-auth_card [data-testid="stMarkdown"] {
        margin-bottom:3px;
    }

    /* Input spacing */
    .st-key-auth_card [data-testid="stTextInput"] {
        margin-bottom:4px;
    }

    /* Input dimensions */
    .st-key-auth_card div[data-baseweb="input"] {
        min-height:44px !important;
    }

    /* Form spacing */
    .st-key-auth_card [data-testid="stForm"] {
        border:0 !important;
        padding:0 !important;
    }

    .st-key-auth_card [data-testid="stFormSubmitButton"] button {
        min-height:44px !important;
        margin-top:5px;
    }

    /* Existing member section */
    .st-key-auth_card .divider {
        margin:12px 0 8px;
    }

    .st-key-auth_card .security {
        margin-top:8px;
    }

    .st-key-auth_card button {
        min-height:44px;
    }
}

/* Mobile and tablet */
@media (max-width:1000px) {
    .st-key-auth_card {
        height:auto !important;
        min-height:0 !important;
        max-height:none !important;
        overflow:visible !important;
    }
}
</style>
"""


def inject_auth_css():
    """Apply the authentication-page styling (call once per page)."""
    st.markdown(AUTH_CSS, unsafe_allow_html=True)
    uri = _photo_uri()
    if uri:
        st.markdown(f'<style>.auth-hero{{background-image:url("{uri}");}}</style>', unsafe_allow_html=True)


def back_to_home_link(key="auth_back"):
    """Small '← Back to home' link at the top of the form card."""
    with st.container(key=key):
        if st.button("← Back to home", key=f"{key}_btn"):
            st.switch_page("app.py")


def live_stats():
    """
    Real numbers for the brand panel, read from the project datasets.
    A value that cannot be calculated is shown as a dash - never invented.
    Returns three (value, label) pairs.
    """
    vehicles, brands, evs = "-", "-", "-"
    try:
        from database.data_loader import load_dataset, resolve_columns

        used, _path, _err = load_dataset("used")
        if used is not None:
            vehicles = f"{len(used):,}"
            brand_col = resolve_columns(used, "used").get("brand")
            if brand_col:
                brands = f"{used[brand_col].nunique():,}"
        ev, _path, _err = load_dataset("ev")
        if ev is not None:
            evs = f"{len(ev):,}"
    except Exception:
        pass  # dataset problems are reported on the data pages, not here
    return [
        (vehicles, "Vehicles analysed"),
        (brands, "Brands covered"),
        (evs, "EV records"),
    ]


_POINT_ICONS = {
    "price": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "compare": '<rect x="3" y="4" width="7" height="16" rx="1.5"/><rect x="14" y="4" width="7" height="16" rx="1.5"/>',
    "insight": '<path d="M3 17l5-5 4 3 8-9"/><path d="M15 6h5v5"/>',
    "ev": '<path d="M13 2L5 14h6l-1 8 8-12h-6z"/>',
}


def _point(icon, text):
    svg = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="1.8" '
           f'stroke-linecap="round" stroke-linejoin="round">{_POINT_ICONS[icon]}</svg>')
    return f'<li><span class="ah-ico">{svg}</span>{text}</li>'


def render_brand_panel(headline_html, copy_html):
    """Left-hand photo panel shared by the login and register pages."""
    stat_html = "".join(
        f'<div class="ah-stat"><b>{value}</b><span>{label}</span></div>' for value, label in live_stats()
    )
    points = "".join([
        _point("price", "AI-powered used-car price estimates"),
        _point("compare", "Compare cars side by side"),
        _point("insight", "Market insights and price factors"),
        _point("ev", "Explore electric vehicles"),
    ])
    st.markdown(
        '<div class="auth-hero"><div>'
        f'<div class="ah-brand">{auth_logo()}<span class="ah-name">AI-AutoInsight</span></div></div>'
        '<div><div class="ah-badge">Smarter Decisions. Better Drives.</div>'
        f'<div class="ah-title">{headline_html}</div>'
        f'<div class="ah-copy">{copy_html}</div>'
        f'<ul class="ah-points">{points}</ul></div>'
        f'<div class="ah-stats">{stat_html}</div></div>',
        unsafe_allow_html=True,
    )