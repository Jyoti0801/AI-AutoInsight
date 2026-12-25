import base64
import html
import io
import os
import re
import sys
from pathlib import Path
import requests
from database.nebula import footer
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st


from database.nebula import (
    empty_state, footer, inject_theme, require_login, section, show_fig, top_nav
)
from database.data_loader import load_dataset, numeric, resolve_columns
from database.nebula import (
    empty_state, footer, inject_theme, require_login, section, show_fig,
)

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY")
st.set_page_config(page_title="EV Explorer | AI-AutoInsight", page_icon="⚡", layout="wide",
                   initial_sidebar_state="collapsed")
inject_theme()
require_login()

st.session_state["active_page"] = "EV Explorer"
top_nav(active="EV Explorer")


ROOT = Path(__file__).resolve().parents[1]
FOREST, GOLD, MINT, CREAM, CHAR = "#064E43", "#D9BC82", "#D7EBE0", "#F6F4EB", "#18332E"
PAGE_SIZE = 12
MAX_COMPARE = 4
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
PALETTE = [FOREST, GOLD, "#2E8B77", "#8C6D2F", "#5FB29E", "#B8975A", "#0B7A68", "#6B7F79", "#A8C9BD"]

st.markdown(f"""
<style>
.evx-hero {{background:linear-gradient(135deg,#fff 0%,{CREAM} 100%);border:1px solid #E4E0D0;border-radius:24px;
  padding:28px 32px;box-shadow:0 10px 30px rgba(6,78,67,.08);}}
.evx-kicker {{color:{GOLD};font-weight:700;letter-spacing:.14em;font-size:.78rem;text-transform:uppercase;}}
.evx-hero h1 {{color:{CHAR};font-size:2.5rem;line-height:1.1;margin:.2rem 0 .5rem 0;font-weight:800;}}
.evx-hero p {{color:#4B5F5A;font-size:1.05rem;margin:0;}}
.evx-kpis {{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:14px;}}
.evx-kpi {{background:#fff;border:1px solid #E4E0D0;border-radius:16px;padding:14px 16px;}}
.evx-kpi b {{display:block;color:{FOREST};font-size:1.45rem;}}
.evx-kpi span {{color:#5C6F6A;font-size:.82rem;}}

  border-radius:999px;padding:6px 22px;margin-top:2px;}}
.evx-side {{background:#fff;border:1px solid #E4E0D0;border-radius:24px;padding:26px 28px;height:100%;
  box-shadow:0 10px 30px rgba(6,78,67,.08);}}
.evx-side h3 {{color:{CHAR};margin:0 0 14px 0;font-weight:800;}}
.evx-ins {{display:flex;gap:14px;align-items:center;margin-bottom:16px;}}
.evx-ico {{width:46px;height:46px;border-radius:50%;background:{MINT};display:flex;align-items:center;
  justify-content:center;font-size:1.3rem;flex:none;}}
.evx-ins b {{color:{CHAR};display:block;font-size:1.02rem;}}
.evx-ins span {{color:#5C6F6A;font-size:.88rem;}}
.evx-cta {{display:block;text-align:center;background:{FOREST};color:#fff !important;font-weight:700;
  border-radius:14px;padding:12px;text-decoration:none !important;margin-top:6px;}}
.evx-card {{background:#fff;border:1px solid #E4E0D0;border-radius:20px;overflow:hidden;
  box-shadow:0 6px 18px rgba(6,78,67,.07);margin-bottom:8px;}}
.evx-card.sel {{border:2px solid {FOREST};}}
.evx-media {{position:relative;height:178px;background:linear-gradient(135deg,{MINT},{CREAM});}}
.evx-media img {{width:100%;height:100%;object-fit:cover;display:block;}}
.evx-ph {{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;color:{FOREST};}}
.evx-ph span {{font-size:2.4rem;}}
.evx-ph small {{color:#6B7F79;}}
.evx-badge {{position:absolute;top:10px;left:10px;background:{FOREST};color:#fff;border-radius:999px;
  font-size:.72rem;font-weight:700;padding:3px 10px;}}
.evx-body {{padding:14px 16px 16px 16px;}}
.evx-brand {{color:#7B8C87;font-size:.78rem;text-transform:uppercase;letter-spacing:.08em;}}
.evx-name {{color:{CHAR};font-weight:800;font-size:1.08rem;min-height:2.6rem;line-height:1.25;}}
.evx-price {{color:{FOREST};font-weight:800;font-size:1.25rem;margin:4px 0 10px 0;}}
.evx-specs {{display:grid;grid-template-columns:1fr 1fr;gap:8px;}}
.evx-spec {{background:{CREAM};border-radius:12px;padding:8px 10px;}}
.evx-spec small {{display:block;color:#6B7F79;font-size:.72rem;}}
.evx-spec b {{color:{CHAR};font-size:.92rem;}}
.evx-panel {{background:#fff;border:2px solid {GOLD};border-radius:22px;padding:22px;margin:8px 0 16px 0;
  box-shadow:0 10px 30px rgba(6,78,67,.10);}}
.evx-tray {{background:{MINT};border:1px solid {FOREST};border-radius:14px;padding:10px 16px;color:{FOREST};
  font-weight:600;margin:6px 0 12px 0;}}
.evx-tray a {{color:{FOREST};text-decoration:underline;}}
.evx-table {{width:100%;border-collapse:separate;border-spacing:0;border:1px solid #E4E0D0;border-radius:16px;
  overflow:hidden;background:#fff;}}
.evx-table th {{background:{FOREST};color:#fff;padding:12px;text-align:left;font-weight:700;}}
.evx-table th small {{display:block;color:{GOLD};font-weight:500;}}
.evx-table td {{padding:11px 12px;border-top:1px solid #EEE9DA;color:{CHAR};}}
.evx-table td:first-child {{color:#5C6F6A;font-weight:600;background:{CREAM};}}
.evx-table td.evx-best {{background:{MINT};font-weight:800;color:{FOREST};}}
.evx-note {{color:#6B7F79;font-size:.85rem;}}
.evx-pick {{background:#fff;border:1px solid #E4E0D0;border-left:5px solid {GOLD};border-radius:14px;padding:14px 16px;height:100%;}}
.evx-pick small {{color:#7B8C87;text-transform:uppercase;letter-spacing:.06em;font-size:.72rem;}}
.evx-pick b {{display:block;color:{CHAR};font-size:1.02rem;margin:3px 0;}}
.evx-pick span {{color:{FOREST};font-weight:700;}}
.evx-pick p {{color:#6B7F79;font-size:.8rem;margin:6px 0 0 0;}}
.evx-result {{background:linear-gradient(135deg,{FOREST},#0B7A68);color:#fff;border-radius:18px;padding:18px 20px;}}
.evx-result small {{color:{GOLD};text-transform:uppercase;letter-spacing:.08em;}}
.evx-result b {{display:block;font-size:1.7rem;}}
@media (max-width:900px){{.evx-kpis{{grid-template-columns:repeat(2,1fr);}}.evx-hero h1{{font-size:1.9rem;}}}}
/* EV FILTER TEXT VISIBILITY FIX */

/* Filter container */
div[data-testid="stVerticalBlockBorderWrapper"]:has([data-testid="stMultiSelect"]),
div[data-testid="stVerticalBlockBorderWrapper"]:has([data-testid="stSelectbox"]) {{
    background: #FFFFFF !important;
}}

/* All filter labels */
[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] *,
[data-testid="stMarkdownContainer"] p {{
    color: #18332E !important;
}}

/* Selectbox and multiselect input areas */
[data-baseweb="select"] > div {{
    background-color: #FFFFFF !important;
    border: 1px solid #C9D8D0 !important;
}}

[data-baseweb="select"] input,
[data-baseweb="select"] span,
[data-baseweb="select"] div {{
    color: #18332E !important;
    -webkit-text-fill-color: #18332E !important;
}}

/* Slider labels and values */
[data-testid="stSlider"] label,
[data-testid="stSlider"] label *,
[data-testid="stSlider"] [data-testid="stMarkdownContainer"] p {{
    color: #18332E !important;
}}

/* Select dropdown options */
[data-baseweb="popover"],
[data-baseweb="popover"] * {{
    color: #18332E !important;
}}
/* ==========================================
   EV EXPLORER — THEME BUTTON COLORS
   Only: Clear Filters, Similar EVs, Show More
   ========================================== */

/* Clear Filters + Show More EVs */
.stApp div.st-key-evx_clear button,
.stApp div.st-key-evx_more button {{
    background: #064E43 !important;
    color: #FFFFFF !important;
    border: 1.5px solid #D9BC82 !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    transition: all 0.2s ease !important;
}}

/* Similar EVs */
.stApp div[class*="st-key-evx_sim_"] button {{
    background: #FFFFFF !important;
    color: #064E43 !important;
    border: 1.5px solid #064E43 !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    transition: all 0.2s ease !important;
}}

/* Hover — Primary buttons */
.stApp div.st-key-evx_clear button:hover,
.stApp div.st-key-evx_more button:hover {{
    background: #0B7A68 !important;
    color: #FFFFFF !important;
    border-color: #D9BC82 !important;
}}

/* Hover — Similar EVs */
.stApp div[class*="st-key-evx_sim_"] button:hover {{
    background: #064E43 !important;
    color: #FFFFFF !important;
    border-color: #D9BC82 !important;
}}

/* Remove unwanted default focus styling */
.stApp div.st-key-evx_clear button:focus,
.stApp div.st-key-evx_more button:focus,
.stApp div[class*="st-key-evx_sim_"] button:focus {{
    box-shadow: 0 0 0 2px rgba(217, 188, 130, 0.35) !important;
}}
/* CLEAR FILTERS */
.stApp div.st-key-evx_clear button,
.stApp div.st-key-evx_clear button p {{
    background-color: #064E43 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}

/* SIMILAR EVs — all card instances */
.stApp div[class*="st-key-evx_sim_"] button,
.stApp div[class*="st-key-evx_sim_"] button p {{
    background-color: #064E43 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}

/* SHOW MORE EVs */
.stApp div.st-key-evx_more button,
.stApp div.st-key-evx_more button p {{
    background-color: #064E43 !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}

/* Force white text on nested elements */
.stApp div.st-key-evx_clear button *,
.stApp div[class*="st-key-evx_sim_"] button *,
.stApp div.st-key-evx_more button * {{
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}
/* VIEW DETAILS */
.stApp div[class*="st-key-evx_det_"] button,
.stApp div[class*="st-key-evx_det_"] button p {{
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}

/* ADD TO COMPARE */
.stApp div[class*="st-key-evx_cmp_"] button,
.stApp div[class*="st-key-evx_cmp_"] button p {{
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}

/* REMOVE FROM COMPARISON */
.stApp div[class*="st-key-evx_cmp_"] button *,
.stApp div[class*="st-key-evx_det_"] button * {{
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}
/* WHAT'S NEXT BUTTON TEXT */
.stApp div[class*="st-key-evx_nav"] button,
.stApp div[class*="st-key-evx_nav"] button * {{
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}

/* ==========================================
   EV EXPLORER — WHITE TEXT FOR PAGE BUTTONS
   Navbar is intentionally excluded
   ========================================== */

/* EV cards: View Details, Add/Remove Compare, Similar EVs */
.stApp div[class*="st-key-evx_det_"] button,
.stApp div[class*="st-key-evx_cmp_"] button,
.stApp div[class*="st-key-evx_sim_"] button,
.stApp div[class*="st-key-evx_pcmp_"] button,
.stApp div[class*="st-key-evx_pclose_"] button,

/* Similar EV close button */
.stApp div.st-key-evx_simclose button,

/* Comparison buttons */
.stApp div[class*="st-key-evx_rm_"] button,
.stApp div.st-key-evx_reset button,
.stApp div.st-key-evx_reset_one button,
.stApp div.st-key-evx_open_compare button,

/* Filter and pagination buttons */
.stApp div.st-key-evx_clear button,
.stApp div.st-key-evx_more button,

/* What's next buttons */
.stApp div.st-key-evx_nav1 button,
.stApp div.st-key-evx_nav2 button,
.stApp div.st-key-evx_nav3 button,
.stApp div.st-key-evx_nav4 button {{
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}

.stApp div[class*="st-key-evx_det_"] button *,
.stApp div[class*="st-key-evx_cmp_"] button *,
.stApp div[class*="st-key-evx_sim_"] button *,
.stApp div[class*="st-key-evx_pcmp_"] button *,
.stApp div[class*="st-key-evx_pclose_"] button *,
.stApp div.st-key-evx_simclose button *,
.stApp div[class*="st-key-evx_rm_"] button *,
.stApp div.st-key-evx_reset button *,
.stApp div.st-key-evx_reset_one button *,
.stApp div.st-key-evx_open_compare button *,
.stApp div.st-key-evx_clear button *,
.stApp div.st-key-evx_more button *,
.stApp div.st-key-evx_nav1 button *,
.stApp div.st-key-evx_nav2 button *,
.stApp div.st-key-evx_nav3 button *,
.stApp div.st-key-evx_nav4 button * {{
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
}}


</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def esc(value):
    return html.escape("" if value is None else str(value), quote=True)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")


def fnum(v, nd=0, unit="", prefix=""):
    if v is None or pd.isna(v):
        return "—"
    return f"{prefix}{v:,.{nd}f}{unit}"


def go(page_path):
    """Navigate with st.switch_page, but only to pages that really exist."""
    if not (ROOT / page_path).exists():
        st.warning(f"The page {page_path} was not found in this project.")
        return
    try:
        st.switch_page(page_path)
    except Exception as exc:  # switch_page's own rerun signal is not an Exception subclass
        st.error(f"Could not open {page_path}: {exc}")


def nav_pill(label, page_path):
    if (ROOT / page_path).exists():
        st.page_link(page_path, label=label)
    else:
        st.caption(label)


def find_column(frame, hints, exclude=(), text_only=False, max_unique=None):
    for c in frame.columns:
        name = str(c).lower()
        if any(h in name for h in hints) and not any(x in name for x in exclude):
            if text_only:
                if frame[c].dtype != object:
                    continue
                n = frame[c].nunique(dropna=True)
                if n < 2 or (max_unique and n > max_unique):
                    continue
            return c
    return None


# ---------------------------------------------------------------------------
# Images: only exact name matches are used, otherwise a neutral placeholder
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def image_index(root_str):
    index = {}
    root = Path(root_str)
    for base in ("assets", "static", "images"):
        folder = root / base
        if folder.exists():
            for f in folder.rglob("*"):
                if f.is_file() and f.suffix.lower() in IMG_EXT:
                    index.setdefault(slug(f.stem), str(f))
    return index


@st.cache_data(show_spinner=False)
def file_to_uri(path_str):
    try:
        data = Path(path_str).read_bytes()
        suffix = Path(path_str).suffix.lower().lstrip(".")
        mime = "image/png" if suffix == "png" else "image/webp" if suffix == "webp" else "image/jpeg"
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(data))
            im.thumbnail((800, 800))
            buf = io.BytesIO()
            if im.mode in ("RGBA", "P", "LA"):
                im.convert("RGBA").save(buf, "PNG")
                mime = "image/png"
            else:
                im.convert("RGB").save(buf, "JPEG", quality=85)
                mime = "image/jpeg"
            data = buf.getvalue()
        except Exception:
            if len(data) > 3_000_000:
                return None
        return f"data:{mime};base64,{base64.b64encode(data).decode()}"
    except Exception:
        return None

@st.cache_data(ttl=3600, show_spinner=False)
def find_online_ev_image(model_name, access_key):
    """
    Search relevant EV images using the existing Unsplash API.
    Results are cached for one hour.
    """
    if not access_key or not model_name:
        return None

    headers = {
        "Authorization": f"Client-ID {access_key}",
        "Accept-Version": "v1"
    }

    queries = [
        f"{model_name} car",
        f"{model_name} automobile"
    ]

    model_words = {
        word.lower()
        for word in re.findall(r"[a-zA-Z0-9]+", model_name)
        if len(word) > 1
    }

    for query in queries:
        try:
            response = requests.get(
                "https://api.unsplash.com/search/photos",
                headers=headers,
                params={
                    "query": query,
                    "per_page": 10,
                    "orientation": "landscape"
                },
                timeout=12
            )

            if response.status_code != 200:
                continue

            results = response.json().get("results", [])

            if not results:
                continue

            best_photo = None
            best_score = -1

            for photo in results:
                searchable_text = " ".join([
                    str(photo.get("alt_description") or ""),
                    str(photo.get("description") or ""),
                    " ".join(
                        str(tag.get("title", ""))
                        for tag in photo.get("tags", [])
                    )
                ]).lower()

                score = sum(
                    1 for word in model_words
                    if word in searchable_text
                )

                if score > best_score:
                    best_score = score
                    best_photo = photo

            if best_photo:
                image_url = (
                    best_photo.get("urls", {}).get("regular")
                    or best_photo.get("urls", {}).get("small")
                )

                if image_url:
                    return image_url

        except requests.RequestException:
            continue
        except Exception:
            continue

    return None

def image_src(rec):
    # 1. Dataset image URL or local image path
    raw = rec.get("img")

    if isinstance(raw, str) and raw.strip() and raw.strip().lower() != "nan":
        r = raw.strip()

        if r.startswith(("http://", "https://")):
            return r

        for cand in (Path(r), ROOT / r):
            if cand.is_file():
                uri = file_to_uri(str(cand))
                if uri:
                    return uri

    # 2. Existing local image folder matching
    index = image_index(str(ROOT))

    for key in (
        slug(rec.get("title", "")),
        slug(rec.get("name", "")),
        slug(f"{rec.get('brand', '')} {rec.get('name', '')}")
    ):
        if key and key in index:
            uri = file_to_uri(index[key])
            if uri:
                return uri

    # 3. Unsplash API fallback
    model_name = str(rec.get("title", "")).strip()

    if not model_name or model_name.lower() == "nan":
        model_name = str(rec.get("name", "")).strip()

    online_image = find_online_ev_image(
        model_name,
        UNSPLASH_ACCESS_KEY
    )

    if online_image:
        return online_image

    # 4. No image found
    return None

# ---------------------------------------------------------------------------
# Load data (existing loader) and build a clean working table
# ---------------------------------------------------------------------------
with st.spinner("Loading electric vehicles..."):
    ev, path, error = load_dataset("ev")
if ev is None:
    empty_state("EV dataset unavailable", error)
    st.stop()

cols = resolve_columns(ev, "ev")
df = ev.reset_index(drop=True).copy()
for key in ("price", "battery", "motor", "range", "energy"):
    if cols.get(key):
        df[cols[key]] = numeric(df, cols[key])

name_col, brand_col = cols.get("name"), cols.get("brand")
cat_col = cols.get("category") or find_column(
    df, ("body", "segment", "category", "vehicle_type", "type"),
    exclude=("fuel", "motor", "battery", "drive", "charg", "connector", "transmission"),
    text_only=True, max_unique=30)
img_col = find_column(df, ("image", "img", "photo", "picture"))

w = pd.DataFrame(index=df.index)
w["brand"] = df[brand_col].astype(str).str.strip().replace("nan", "") if brand_col else ""
w["name"] = (df[name_col].astype(str).str.strip().replace("nan", "") if name_col
             else pd.Series([f"EV {i + 1}" for i in df.index], index=df.index))
w["title"] = [n if (not b or b.lower() in n.lower()) else f"{b} {n}".strip()
              for b, n in zip(w["brand"], w["name"])]
w["category"] = df[cat_col].astype(str).str.strip().replace("nan", "") if cat_col else ""
w["img"] = df[img_col] if img_col else None
w["price"] = df[cols["price"]] if cols.get("price") else np.nan
w["range"] = df[cols["range"]] if cols.get("range") else np.nan
w["battery"] = df[cols["battery"]] if cols.get("battery") else np.nan
w["motor"] = df[cols["motor"]] if cols.get("motor") else np.nan

energy_raw = df[cols["energy"]] if cols.get("energy") else pd.Series(np.nan, index=df.index)
energy_raw = energy_raw.where(energy_raw > 0)
# The column is read as kWh/km (as the original page did); values above 5 can only be Wh/km.
energy_is_wh = energy_raw.notna().any() and float(energy_raw.median()) > 5
w["energy_wh"] = energy_raw if energy_is_wh else energy_raw * 1000

avail = {k for k in ("price", "range", "battery", "motor", "energy_wh") if w[k].notna().any()}

if len(df) == 0:
    empty_state("No EV records", "The EV dataset is empty.")
    st.stop()

# ---------------------------------------------------------------------------
# Session state (own keys: evf_ = filters, evx_ = page state)
# ---------------------------------------------------------------------------
st.session_state.setdefault("evx_compare", [])
st.session_state.setdefault("evx_shown", PAGE_SIZE)
st.session_state["evx_compare"] = [i for i in st.session_state["evx_compare"] if i in w.index]


def clear_filters():
    for k in [k for k in st.session_state if str(k).startswith("evf_")]:
        del st.session_state[k]
    st.session_state["evx_shown"] = PAGE_SIZE
    st.session_state.pop("evx_similar", None)


def toggle_compare(i):
    lst = st.session_state["evx_compare"]
    if i in lst:
        lst.remove(i)
    elif len(lst) >= MAX_COMPARE:
        st.session_state["evx_msg"] = ("warning", f"You can compare up to {MAX_COMPARE} EVs. Remove one first.")
    else:
        lst.append(i)


def reset_compare():
    st.session_state["evx_compare"] = []

def open_ev_comparison():
    """Pass selected EV records to the existing Compare Cars page."""
    selected_indices = st.session_state.get("evx_compare", [])

    if not selected_indices:
        st.warning("Please select at least one electric vehicle to compare.")
        return

    ev_records = []

    for index in selected_indices[:MAX_COMPARE]:
        if index not in w.index:
            continue

        row = w.loc[index]

        record = {}
        for field in [
            "brand",
            "name",
            "title",
            "category",
            "img",
            "price",
            "range",
            "battery",
            "motor",
            "energy_wh",
        ]:
            value = row.get(field)

            try:
                missing = pd.isna(value)
                if isinstance(missing, bool) and missing:
                    value = None
            except (TypeError, ValueError):
                pass

            if hasattr(value, "item"):
                value = value.item()

            record[field] = value

        record["vehicle_type"] = "ev"
        ev_records.append(record)

    if not ev_records:
        st.warning("No valid EV records were found. Please select again.")
        return

    # Keep EV selections separate from used-car comparison selections.
    st.session_state["cmp_ev_records"] = ev_records
    st.session_state["cmp_mode"] = "ev"

    st.switch_page("pages/comparison.py")



def open_detail(i):
    st.session_state["evx_detail"] = i


def close_detail():
    st.session_state.pop("evx_detail", None)


def explore_ev_charging(i):
    """Open the shared Map page with EV charging station search context."""

    if i not in w.index:
        st.warning("Please select a valid electric vehicle.")
        return

    rec = w.loc[i]

    # Find the EV's city from the existing dataset.
    city_col = find_column(
        df,
        ("city", "city_name", "registered_city", "location"),
        exclude=("image", "url", "address", "dealer"),
        text_only=True
    )

    city = ""

    if city_col:
        value = df.at[i, city_col]
        if pd.notna(value):
            city = str(value).strip()

    # Send the context expected by map_view.py.
    st.session_state["map_context"] = {
        "purpose": "care",
        "sub": "ev",
        "city": city,
        "selected_ev_name": str(rec["title"]),
        "selected_ev_index": int(i),
        "source_page": "ev_analytics",
    }

    st.session_state["selected_ev_index"] = int(i)
    st.session_state["selected_ev_name"] = str(rec["title"])

    # Navigate to the existing Map page.
    st.switch_page("pages/map_view.py")


def go(page_path):
    """Navigate only to an existing page."""
    if not (ROOT / page_path).exists():
        st.warning(f"The page {page_path} was not found in this project.")
        return

    st.switch_page(page_path)


def open_similar(i):
    st.session_state["evx_similar"] = i


def close_similar():
    st.session_state.pop("evx_similar", None)


def show_more():
    st.session_state["evx_shown"] += PAGE_SIZE


# ---------------------------------------------------------------------------
# Hero (follows the reference: title card + fuel tabs on the left, EV Insights card on the right)
# ---------------------------------------------------------------------------
tot = len(w)
kp = [("EVs available", f"{tot:,}")]
kp.append(("Average price", fnum(w["price"].mean(), 1, " lakh", "₹ ") if "price" in avail else "—"))
kp.append(("Average range", fnum(w["range"].mean(), 0, " km") if "range" in avail else "—"))
kp.append(("Average battery", fnum(w["battery"].mean(), 1, " kWh") if "battery" in avail else "—"))
kpi_html = "".join(f'<div class="evx-kpi"><b>{esc(v)}</b><span>{esc(k)}</span></div>' for k, v in kp)

hero_l, hero_r = st.columns([1.75, 1], gap="large")
with hero_l:
    st.markdown(
        '<div class="evx-hero"><div class="evx-kicker">Fuel &amp; EV Explorer</div>'
        "<h1>Explore Electric Vehicles</h1>"
        "<p>Discover electric vehicles, understand their performance and find the right EV for your driving needs.</p>"
        f'<div class="evx-kpis">{kpi_html}</div></div>',
        unsafe_allow_html=True)
    t1, t2, t3, _sp = st.columns([1, 1, 1, 5])

    with t1:
        nav_pill("Petrol", "pages/discover_cars.py")
    with t2:
        nav_pill("Diesel", "pages/discover_cars.py")
    with t3:
        nav_pill("CNG", "pages/discover_cars.py")

with hero_r:
    longest = w.loc[w["range"].idxmax()] if "range" in avail else None
    cheapest = w.loc[w["price"].idxmin()] if "price" in avail else None
    items = ""
    if longest is not None:
        items += (f'<div class="evx-ins"><div class="evx-ico">🔋</div><div><b>Longest range</b>'
                  f'<span>{esc(fnum(longest["range"], 0, " km"))} · {esc(longest["title"])}</span></div></div>')
    if cheapest is not None:
        items += (f'<div class="evx-ins"><div class="evx-ico">💰</div><div><b>Most affordable</b>'
                  f'<span>{esc(fnum(cheapest["price"], 2, " lakh", "₹ "))} · {esc(cheapest["title"])}</span></div></div>')
    st.markdown(f'<div class="evx-side"><h3>EV Insights</h3>{items}'
                '<a class="evx-cta" href="#ev-results">Explore EVs →</a></div>', unsafe_allow_html=True)

msg = st.session_state.pop("evx_msg", None)
if msg:
    getattr(st, msg[0])(msg[1])

if avail.isdisjoint({"range", "battery"}):
    st.info("Range and battery details were not found in this dataset, so some filters and charts are hidden. "
            f"Columns in {path.name}: {', '.join(map(str, ev.columns[:25]))}")

# ---------------------------------------------------------------------------
# Discovery: filters (only for columns that exist)
# ---------------------------------------------------------------------------
st.markdown('<div id="ev-results"></div>', unsafe_allow_html=True)
section("Find your EV", "Narrow down by budget, driving range, battery and brand.")

SORTS = {
    "Price: low to high": ("price", True),
    "Price: high to low": ("price", False),
    "Range: longest first": ("range", False),
    "Battery: largest first": ("battery", False),
    "Efficiency: most efficient first": ("energy_wh", True),
    "Name: A to Z": ("title", True),
}
sort_options = [k for k, (c, _) in SORTS.items() if c == "title" or c in avail]


def range_filter(container, label, series, key, step, unit):
    s = series.dropna()
    if s.empty:
        return None
    lo, hi = float(np.floor(s.min())), float(np.ceil(s.max()))
    if lo >= hi:
        return None
    picked = container.slider(f"{label} ({unit})", lo, hi, (lo, hi), step=step, key=key)
    return None if tuple(picked) == (lo, hi) else picked


mask = pd.Series(True, index=w.index)
with st.container(border=True):
    r1 = st.columns([2, 2, 2])
    brands = sorted(b for b in w["brand"].unique() if b)
    if brands:
        chosen = r1[0].multiselect("Brand", brands, key="evf_brand", placeholder="All brands")
        if chosen:
            mask &= w["brand"].isin(chosen)
    cats = sorted(c for c in w["category"].unique() if c)
    if cats:
        chosen_cat = r1[1].multiselect("Vehicle category", cats, key="evf_cat", placeholder="All categories")
        if chosen_cat:
            mask &= w["category"].isin(chosen_cat)
    sort_label = r1[2].selectbox("Sort by", sort_options, key="evf_sort")

    slider_specs = [("price", "Price", 0.5, "lakh INR", "evf_price"),
                    ("range", "Driving range", 5.0, "km", "evf_range"),
                    ("battery", "Battery capacity", 1.0, "kWh", "evf_battery"),
                    ("motor", "Motor power", 5.0, "kW", "evf_motor")]
    active = [s for s in slider_specs if s[0] in avail]
    if active:
        r2 = st.columns(len(active))
        for slot, (key, label, step, unit, skey) in zip(r2, active):
            picked = range_filter(slot, label, w[key], skey, step, unit)
            if picked:
                mask &= w[key].between(picked[0], picked[1])

sig = repr((sorted(st.session_state.get("evf_brand", [])), sorted(st.session_state.get("evf_cat", [])),
            st.session_state.get("evf_price"), st.session_state.get("evf_range"),
            st.session_state.get("evf_battery"), st.session_state.get("evf_motor"),
            st.session_state.get("evf_sort")))
if st.session_state.get("evx_sig") != sig:
    st.session_state["evx_sig"] = sig
    st.session_state["evx_shown"] = PAGE_SIZE

f = w[mask]
sort_col, sort_asc = SORTS[sort_label]
f = f.sort_values(sort_col, ascending=sort_asc, na_position="last")

bar_l, bar_r = st.columns([4, 1])
bar_l.markdown(f"**{len(f):,}** of {len(w):,} EVs match your filters")
bar_r.button("Clear filters", on_click=clear_filters, use_container_width=True, key="evx_clear")

sel = st.session_state["evx_compare"]
if sel:
    names = ", ".join(esc(w.at[i, "title"]) for i in sel)
    st.markdown(f'<div class="evx-tray">Comparing {len(sel)}/{MAX_COMPARE}: {names} · '
                '<a href="#ev-compare">Jump to comparison</a></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Cards and detail panel
# ---------------------------------------------------------------------------
def card_html(i):
    rec = w.loc[i].to_dict()
    src = image_src(rec)
    media = (f'<img src="{esc(src)}" alt="{esc(rec["title"])}">' if src else
             '<div class="evx-ph"><span>⚡</span><small>Photo not available</small></div>')
    chosen_flag = i in st.session_state["evx_compare"]
    badge = '<span class="evx-badge">In comparison</span>' if chosen_flag else ""
    specs = [("Range", fnum(rec["range"], 0, " km")), ("Battery", fnum(rec["battery"], 1, " kWh")),
             ("Motor", fnum(rec["motor"], 0, " kW")), ("Energy use", fnum(rec["energy_wh"], 0, " Wh/km"))]
    spec_html = "".join(f'<div class="evx-spec"><small>{k}</small><b>{esc(v)}</b></div>' for k, v in specs)
    return (f'<div class="evx-card{" sel" if chosen_flag else ""}"><div class="evx-media">{media}{badge}</div>'
            f'<div class="evx-body"><div class="evx-brand">{esc(rec["brand"]) or "&nbsp;"}</div>'
            f'<div class="evx-name">{esc(rec["title"])}</div>'
            f'<div class="evx-price">{esc(fnum(rec["price"], 2, " lakh", "₹ "))}</div>'
            f'<div class="evx-specs">{spec_html}</div></div></div>')


def render_cards(ids, ctx):
    ids = list(ids)
    for start in range(0, len(ids), 3):
        row = st.columns(3, gap="medium")
        for slot, i in zip(row, ids[start:start + 3]):
            with slot:
                st.markdown(card_html(i), unsafe_allow_html=True)
                st.button("View Details", key=f"evx_det_{ctx}_{i}", on_click=open_detail, args=(i,),
                          use_container_width=True)
                b1, b2 = st.columns(2)
                in_cmp = i in st.session_state["evx_compare"]
                b1.button("✓ Remove" if in_cmp else "Add to Compare", key=f"evx_cmp_{ctx}_{i}",
                          on_click=toggle_compare, args=(i,), use_container_width=True,
                          type="primary" if in_cmp else "secondary")
                b2.button("Similar EVs", key=f"evx_sim_{ctx}_{i}", on_click=open_similar, args=(i,),
                          use_container_width=True, help="Show EVs close in price, range and battery.")


USED = {c for c in (cols.get(k) for k in ("price", "battery", "motor", "range", "energy", "name", "brand")) if c}
USED |= {c for c in (cat_col, img_col) if c}
SKIP = ("id", "url", "img", "image", "photo", "picture", "unnamed", "link")


def detail_panel(i):
    rec = w.loc[i].to_dict()
    src = image_src(rec)
    media = (f'<img src="{esc(src)}" style="width:100%;border-radius:16px;" alt="{esc(rec["title"])}">' if src else
             '<div class="evx-media" style="border-radius:16px;"><div class="evx-ph"><span>⚡</span>'
             '<small>Photo not available</small></div></div>')
    main = [("Price", fnum(rec["price"], 2, " lakh INR", "₹ ")), ("Driving range", fnum(rec["range"], 0, " km")),
            ("Battery capacity", fnum(rec["battery"], 1, " kWh")), ("Motor power", fnum(rec["motor"], 0, " kW")),
            ("Energy consumption", fnum(rec["energy_wh"], 0, " Wh/km"))]
    if rec["category"]:
        main.append(("Category", rec["category"]))
    main_html = "".join(f'<div class="evx-spec"><small>{esc(k)}</small><b>{esc(v)}</b></div>' for k, v in main)
    extras = []
    for c in df.columns:
        if c in USED or any(s in str(c).lower() for s in SKIP):
            continue
        v = df.at[i, c]
        if pd.isna(v) or str(v).strip() == "":
            continue
        extras.append((str(c).replace("_", " ").strip().title(),
                       f"{v:,.2f}".rstrip("0").rstrip(".") if isinstance(v, (float, np.floating)) else str(v)))
    extra_html = "".join(f'<div class="evx-spec"><small>{esc(k)}</small><b>{esc(v)}</b></div>'
                         for k, v in extras[:12])
    st.markdown('<div class="evx-panel">', unsafe_allow_html=True)
    a, b = st.columns([1, 1.4], gap="large")
    with a:
        st.markdown(media, unsafe_allow_html=True)
    with b:
        st.markdown(f'<div class="evx-brand">{esc(rec["brand"])}</div>'
                    f'<div style="font-size:1.6rem;font-weight:800;color:{CHAR};">{esc(rec["title"])}</div>'
                    f'<div class="evx-specs" style="margin-top:12px;">{main_html}</div>'
                    + (f'<div class="evx-brand" style="margin:14px 0 6px 0;">More specifications</div>'
                       f'<div class="evx-specs">{extra_html}</div>' if extra_html else ""),
                    unsafe_allow_html=True)
        c1, c2 = st.columns(2)

        in_cmp = i in st.session_state["evx_compare"]

        c1.button(
            "Remove from comparison" if in_cmp else "Add to Compare",
            key=f"evx_pcmp_{i}",
            on_click=toggle_compare,
            args=(i,),
            use_container_width=True
        )

        c2.button(
            "Close details",
            key=f"evx_pclose_{i}",
            on_click=close_detail,
            use_container_width=True
        )

        st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)

        if st.button(
            " Explore Charging Stations for This EV →",
            key=f"evx_charging_map_{i}",
            use_container_width=True,
            type="primary"
        ):
            explore_ev_charging(i)
        st.markdown("</div>", unsafe_allow_html=True)


def similar_ids(i, n=6):
    base = w.loc[i]
    dist = pd.Series(0.0, index=w.index)
    used = 0
    for k in ("price", "range", "battery"):
        if k in avail and pd.notna(base[k]) and base[k] != 0:
            dist += ((w[k] - base[k]).abs() / abs(base[k])).fillna(1.0)
            used += 1
    if not used:
        return []
    return dist.drop(index=i).nsmallest(n).index.tolist()


det = st.session_state.get("evx_detail")
if det is not None and det in w.index:
    detail_panel(det)

sim = st.session_state.get("evx_similar")
if sim is not None and sim in w.index:
    st.markdown(f"#### EVs similar to {w.at[sim, 'title']}")
    st.caption("Chosen by closeness in price, driving range and battery capacity across all EVs "
               "(your filters are not applied here).")
    sids = similar_ids(sim)
    if sids:
        render_cards(sids, "sim")
    else:
        st.info("Not enough price, range or battery details to find similar EVs for this model.")
    st.button("Close similar EVs", on_click=close_similar, key="evx_simclose")
    st.divider()

# ---------------------------------------------------------------------------
# Results grid
# ---------------------------------------------------------------------------
if f.empty:
    empty_state("No EVs match these filters", "Widen your budget or range, or press Clear filters.")
else:
    shown = st.session_state["evx_shown"]
    render_cards(f.index[:shown], "grid")
    if len(f) > shown:
        st.button(f"Show more EVs ({len(f) - shown:,} remaining)", on_click=show_more,
                  use_container_width=True, key="evx_more")

# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
st.markdown('<div id="ev-compare"></div>', unsafe_allow_html=True)
section("Compare EVs", f"Pick up to {MAX_COMPARE} EVs with Add to Compare and see them side by side.")

METRICS = [("Price", "price", 2, " lakh", True, "₹ "), ("Driving range", "range", 0, " km", False, ""),
           ("Battery capacity", "battery", 1, " kWh", False, ""), ("Motor power", "motor", 0, " kW", False, ""),
           ("Energy consumption", "energy_wh", 0, " Wh/km", True, "")]
sel = st.session_state["evx_compare"]
if len(sel) < 2:
    st.info("Select at least two EVs using **Add to Compare** on the cards above. "
            f"Currently selected: {len(sel)}.")
    if sel:
        st.button("Reset comparison", on_click=reset_compare, key="evx_reset_one")
else:
    rm = st.columns(len(sel))
    for slot, i in zip(rm, sel):
        slot.button(f"Remove {w.at[i, 'title'][:22]}", key=f"evx_rm_{i}", on_click=toggle_compare,
                    args=(i,), use_container_width=True)
    head = "".join(f'<th>{esc(w.at[i, "title"])}<small>{esc(w.at[i, "brand"])}</small></th>' for i in sel)
    rows = ""
    for label, key, nd, unit, lower, pre in METRICS:
        if key not in avail:
            continue
        vals = [w.at[i, key] for i in sel]
        valid = [v for v in vals if pd.notna(v)]
        best = (min(valid) if lower else max(valid)) if len(valid) >= 2 else None
        cells = "".join(
            f'<td class="{"evx-best" if best is not None and pd.notna(v) and v == best else ""}">'
            f'{esc(fnum(v, nd, unit, pre))}</td>' for v in vals)
        rows += f"<tr><td>{label}</td>{cells}</tr>"
    st.markdown(f'<table class="evx-table"><tr><th>Specification</th>{head}</tr>{rows}</table>',
                unsafe_allow_html=True)
    st.markdown('<p class="evx-note">Highlighted cells are the strongest value in each row: lowest price and '
                'energy use, highest range, battery and motor power.</p>', unsafe_allow_html=True)
    
    k1, k2 = st.columns(2)
    k1.button("Reset comparison", on_click=reset_compare, key="evx_reset", use_container_width=True)
    if k2.button("Open Compare Cars page", key="evx_open_compare", use_container_width=True):
        open_ev_comparison()
    st.caption("This table compares EVs from the EV dataset. The Compare Cars page compares used cars.")

# ---------------------------------------------------------------------------
# Charging cost calculator
# ---------------------------------------------------------------------------
section("Charging cost calculator", "Estimate what charging an EV will cost you.")
median_wh = w["energy_wh"].median() if "energy_wh" in avail else np.nan
st.session_state.setdefault("evx_calc_km", 40.0)
st.session_state.setdefault("evx_calc_wh", float(round(median_wh)) if pd.notna(median_wh) else 150.0)
st.session_state.setdefault("evx_calc_tariff", 8.0)
st.session_state.setdefault("evx_calc_eff", 90)


def apply_pick():
    i = st.session_state.get("evx_calc_pick")
    if i is not None and i in w.index and pd.notna(w.at[i, "energy_wh"]):
        st.session_state["evx_calc_wh"] = float(round(w.at[i, "energy_wh"]))


with st.container(border=True):
    if "energy_wh" in avail:
        pool = list(dict.fromkeys(st.session_state["evx_compare"] +
                                  f.dropna(subset=["energy_wh"]).index[:150].tolist()))
        st.selectbox("Use an EV's energy consumption (optional)", [None] + pool,
                     format_func=lambda i: "Enter manually" if i is None else
                     f"{w.at[i, 'title']} — {fnum(w.at[i, 'energy_wh'], 0, ' Wh/km')}",
                     key="evx_calc_pick", on_change=apply_pick,
                     help="Lists EVs from your comparison and current results that have energy data.")
    c1, c2, c3, c4 = st.columns(4)
    km = c1.number_input("Daily driving distance (km)", min_value=0.0, max_value=1000.0, step=5.0,
                         key="evx_calc_km")
    wh = c2.number_input("Energy consumption (Wh per km)", min_value=1.0, max_value=1000.0, step=5.0,
                         key="evx_calc_wh", help="How much battery energy the EV uses per km.")
    tariff = c3.number_input("Electricity cost (₹ per unit/kWh)", min_value=0.0, max_value=100.0, step=0.5,
                             key="evx_calc_tariff", help="Edit this to match your own electricity bill.")
    eff = c4.slider("Charging efficiency (%)", 70, 100, key="evx_calc_eff",
                    help="Some energy is lost as heat while charging, so you pay for slightly more than the battery uses.")

daily_kwh = km * wh / 1000 / (eff / 100)
daily_cost = daily_kwh * tariff
r1, r2, r3 = st.columns(3)
for slot, label, val in ((r1, "Per day", daily_cost), (r2, "Per month (30 days)", daily_cost * 30),
                         (r3, "Per year (365 days)", daily_cost * 365)):
    slot.markdown(f'<div class="evx-result"><small>{label}</small><b>₹ {val:,.0f}</b></div>',
                  unsafe_allow_html=True)
st.caption(f"Formula: daily distance × energy per km ÷ charging efficiency × electricity price = "
           f"{km:,.0f} km × {wh:,.0f} Wh/km ÷ 1000 ÷ {eff}% × ₹{tariff:,.2f} = ₹{daily_cost:,.2f} per day "
           f"({daily_kwh:,.2f} kWh drawn from the grid). These are estimates; actual costs depend on your "
           "charging efficiency, driving style and local electricity tariff.")

# ---------------------------------------------------------------------------
# Customer-friendly insights (based on the currently filtered EVs)
# ---------------------------------------------------------------------------
section("Quick picks from your results", "Each pick says exactly what it is based on.")
picks = []
if not f.empty:
    if "range" in avail and f["range"].notna().any():
        r = f.loc[f["range"].idxmax()]
        picks.append(("Longest driving range", r["title"], fnum(r["range"], 0, " km"),
                      "Highest claimed range among the EVs currently shown."))
    if "price" in avail and f["price"].notna().any():
        r = f.loc[f["price"].idxmin()]
        picks.append(("Most affordable", r["title"], fnum(r["price"], 2, " lakh", "₹ "),
                      "Lowest price among the EVs currently shown."))
    if "battery" in avail and f["battery"].notna().any():
        r = f.loc[f["battery"].idxmax()]
        picks.append(("Biggest battery", r["title"], fnum(r["battery"], 1, " kWh"),
                      "Largest battery capacity; a bigger battery usually means fewer charging stops."))
    if "energy_wh" in avail and f["energy_wh"].notna().any():
        r = f.loc[f["energy_wh"].idxmin()]
        picks.append(("Most energy-efficient", r["title"], fnum(r["energy_wh"], 0, " Wh/km"),
                      "Uses the least energy per km, so it costs less to run."))
if picks:
    for slot, (t, n, v, d) in zip(st.columns(len(picks)), picks):
        slot.markdown(f'<div class="evx-pick"><small>{esc(t)}</small><b>{esc(n)}</b><span>{esc(v)}</span>'
                      f'<p>{esc(d)}</p></div>', unsafe_allow_html=True)
else:
    st.info("Quick picks appear once there are EVs matching your filters.")


# ---------------------------------------------------------------------------
# What's next: navigation to the rest of the app
# ---------------------------------------------------------------------------
section("What's next?", "Keep exploring with the rest of AI-AutoInsight.")
n1, n2, n3, n4 = st.columns(4)
if n1.button("Explore All Cars", use_container_width=True, key="evx_nav1"):
    go("pages/discover_cars.py")
if n2.button("Compare Cars", use_container_width=True, key="evx_nav2"):
    go("pages/comparison.py")
if n3.button("Find Your Car", use_container_width=True, key="evx_nav3"):
    go("pages/recommendations.py")
if n4.button("AI Car Advisor", use_container_width=True, key="evx_nav4"):
    go("pages/ai_advisor.py")

# ---------------------------------------------------------------------------
# Existing features kept: full table and CSV download of the filtered EVs
# ---------------------------------------------------------------------------
with st.expander("Full EV specification table and download"):
    st.dataframe(df.loc[f.index].head(500), use_container_width=True, hide_index=True)
    st.download_button("Download filtered EV data (CSV)", df.loc[f.index].to_csv(index=False).encode("utf-8"),
                       file_name="ai_autoinsight_ev_filtered.csv", mime="text/csv")
st.caption(f"EV prices are in lakh INR and are not comparable with used-car sale prices, which are in INR. "
           f"Source: {path.name}")

footer()