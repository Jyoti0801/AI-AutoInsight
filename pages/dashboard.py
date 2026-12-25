import base64
import html
import io
import os
import re
import sys
import requests
from database.nebula import footer

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(PROJECT_ROOT))

from dotenv import load_dotenv

load_dotenv(PROJECT_ROOT / ".env")

UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()


import pandas as pd
import streamlit as st

from database.data_loader import load_dataset, numeric, resolve_columns
from database.nebula import (
    find_hero_image,
    footer,
    inject_theme,
    require_login,
    top_nav,
)

# =========================================================
# PAGE SETUP (same order as the other customer pages)
# =========================================================
st.set_page_config(
    page_title="My Dashboard | AI-AutoInsight",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="collapsed",
)

top_nav(active="Dashboard")
inject_theme()
require_login()

FOREST = "#064E43"
GOLD = "#D9BC82"
TEXT = "#202824"

# Existing project pages (first file that exists is used, like Browse Cars).
BROWSE_PAGES = ["pages/discover_cars.py", "pages/browse_cars.py", "pages/used_cars.py"]
PRICE_PAGES = ["pages/price_prediction.py", "pages/predict_price.py"]
COMPARE_PAGES = ["pages/comparison.py", "pages/compare_cars.py"]
ADVISOR_PAGES = ["pages/ai_advisor.py", "ai_advisor.py"]
CARE_PAGES = ["pages/maintenance.py", "pages/car_care.py"]
EV_PAGES = ["pages/ev_analytics.py"]



IMAGE_DIR = PROJECT_ROOT / "images" / "cars"
IMAGE_EXTENSIONS = (".webp", ".jpg", ".jpeg", ".png")
SHOWN_PER_CARD = 3

ss = st.session_state

# =========================================================
# STYLE (scoped to db- classes and db_ container keys)
# =========================================================
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@1,600&display=swap');
.stApp { background: #E9EFEB; }
.block-container { max-width: 1400px; }

/* ---------- hero ---------- */
.db-hero {
    position: relative; overflow: hidden; border-radius: 22px; min-height: 300px;
    padding: 34px 38px; margin: 0 0 22px 0; color: #fff;
    background-color: __FOREST__; background-size: cover; background-position: center right;
    box-shadow: 0 14px 34px rgba(6, 78, 67, .20);
    display: flex; flex-direction: column; justify-content: center;
}
.db-hero h1 {
    color: #fff !important; font-size: clamp(30px, 3.4vw, 42px) !important; font-weight: 800 !important;
    margin: 0 0 6px 0 !important; padding: 0 !important; line-height: 1.12 !important; letter-spacing: -.5px;
}
.db-hero p.db-sub { color: rgba(255,255,255,.88); font-size: 17px; margin: 0 0 26px 0; }
.db-art { position: absolute; right: 3%; bottom: 8%; width: 46%; max-width: 560px; opacity: .96; }
.db-art svg { width: 100%; height: auto; display: block; }
.db-tag {
    position: absolute; right: 34px; bottom: 26px; text-align: right; z-index: 2;
    font-family: 'Playfair Display', Georgia, serif; font-style: italic; font-weight: 600;
    font-size: clamp(20px, 2.2vw, 30px); line-height: 1.15; color: __GOLD__;
    text-shadow: 0 2px 10px rgba(0,0,0,.45);
}
.db-tiles { display: flex; flex-wrap: wrap; gap: 14px; position: relative; z-index: 2; }
.db-tile {
    background: #fff; border-radius: 14px; padding: 14px 20px; min-width: 132px;
    display: flex; align-items: center; gap: 14px; box-shadow: 0 8px 20px rgba(0,0,0,.14);
    border-bottom: 3px solid __GOLD__;
}
.db-tile svg { flex: 0 0 30px; }
.db-tile .n { font-size: 26px; font-weight: 800; color: __TEXT__; line-height: 1; }
.db-tile .l { font-size: 12.5px; color: #5C6B66; margin-top: 3px; }
@media (max-width: 900px) {
    .db-hero { padding: 26px 22px; min-height: 0; }
    .db-art, .db-tag { display: none; }
}


/* ---------- dashboard cards ---------- */
[class*="st-key-db_card_"] {
    background: #FFFFFF !important;
    border: 1px solid #D3DED7 !important;
    border-top: 4px solid __FOREST__ !important;
    border-radius: 20px !important;
    padding: 18px 16px 16px 16px !important;
    box-shadow: 0 6px 20px rgba(6, 78, 67, .06) !important;

    min-height: 430px !important;
    height: auto !important;
    flex: 1 0 auto !important;

    display: flex !important;
    flex-direction: column !important;
}
[data-testid="stColumn"] div:has([class*="st-key-db_card_"]) {
    display: flex; flex-direction: column; flex: 1 0 auto;
}
[class*="st-key-db_card_quick"] { border-top-color: __GOLD__ !important; }
/* Narrower windows: let the three cards wrap instead of squeezing */
@media (max-width: 1150px) {
    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [class*="st-key-db_card_"]) {
        flex-wrap: wrap;
    }
    [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [class*="st-key-db_card_"]) > [data-testid="stColumn"] {
        flex: 1 1 360px !important; min-width: min(360px, 100%) !important;
    }
}
.db-title { font-size: 19px; font-weight: 800; color: __TEXT__; display: flex; align-items: center; gap: 8px; padding-top: 6px; }
[class*="st-key-db_all_"] button {
    background: transparent !important; border: none !important; box-shadow: none !important;
    color: __TEXT__ !important; font-weight: 700 !important; min-height: 0 !important; padding: 6px 0 !important;
    justify-content: flex-end;
}
[class*="st-key-db_all_"] button:hover { color: __FOREST__ !important; text-decoration: underline; }
.db-item {
    display: flex; align-items: center; gap: 12px;
    padding: 10px; min-height: 92px;
    background: #F3F7F4; border: 1px solid #E1EAE4; border-radius: 14px;
}
.db-item > div:last-child { min-width: 0; }
.db-thumb {
    flex: 0 0 88px; width: 88px; height: 66px; border-radius: 11px; overflow: hidden;
    background: #EAF2EE; display: flex; align-items: center; justify-content: center;
    position: relative;
}
.db-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.db-photo-credit {
    position: absolute;
    bottom: 2px;
    right: 3px;
    font-size: 7px;
    line-height: 1.2;
    padding: 2px 3px;
    border-radius: 3px;
    background: rgba(255,255,255,.88);
    color: #18332E;
    max-width: 94%;
    white-space: nowrap;
    overflow: hidden;
}

.db-photo-credit a {
    color: #064E43;
    text-decoration: none;
}
.db-thumb svg { width: 70%; height: auto; }
.db-name { font-weight: 800; font-size: 14.5px; color: __TEXT__; line-height: 1.3; }
.db-spec { font-size: 12.5px; color: #5C6B66; margin: 2px 0 7px 0; }
.db-chip {
    display: inline-flex; align-items: center; gap: 6px; padding: 4px 12px; border-radius: 8px;
    font-size: 12.5px; font-weight: 700; background: #E3F1EA; color: #0B5A3D;
}
.db-chip.saved { background: #F8F0DC; color: #6B5314; }
.db-empty { text-align: center; padding: 22px 8px 10px 8px; color: #5C6B66; font-size: 14px; line-height: 1.5; }
.db-empty b { display: block; color: __TEXT__; font-size: 16px; margin-bottom: 4px; }
[class*="st-key-db_open_"] button {
    border: 1.5px solid __FOREST__ !important; color: __FOREST__ !important; background: #fff !important;
    border-radius: 10px !important; font-weight: 700 !important; min-height: 38px;
    padding: 4px 6px !important;
}
[class*="st-key-db_open_"] button p { font-size: 12.5px !important; line-height: 1.2 !important; }
[class*="st-key-db_open_"] button:hover { background: #E3F1EA !important; }


/* ---------- quick actions ---------- */
[class*="st-key-db_qa_"] {
    width: 100%;
}

[class*="st-key-db_qa_"] button {
    width: 100% !important; height: 96px !important; padding: 8px !important;
    background: #F3F7F4 !important; border: 1px solid #DCE7E0 !important;
    border-radius: 14px !important; box-shadow: none !important;
    color: __TEXT__ !important; transition: all .2s ease !important;
}
[class*="st-key-db_qa_"] button > div,
[class*="st-key-db_qa_"] button > div > span {
    display: flex !important; flex-direction: column !important;
    align-items: center !important; justify-content: center !important; gap: 7px !important;
}
[class*="st-key-db_qa_"] button p {
    font-size: 13px !important; font-weight: 700 !important; margin: 0 !important;
    line-height: 1.25 !important; text-align: center;
}
[class*="st-key-db_qa_"] button span[data-testid="stIconMaterial"] {
    color: __FOREST__ !important; font-size: 26px !important;
}
[class*="st-key-db_qa_"] button:hover {
    background: __FOREST__ !important; border-color: __FOREST__ !important;
    color: #FFFFFF !important;
}
[class*="st-key-db_qa_"] button:hover span[data-testid="stIconMaterial"] { color: __GOLD__ !important; }
[class*="st-key-db_qa_"] button:hover p { color: #FFFFFF !important; }
[class*="st-key-db_qa_"] button:disabled { opacity: 0.45 !important; }

/* ---------- toolkit panel ---------- */
.st-key-db_toolkit {
    background: #FFFFFF; border: 1px solid #D3DED7; border-top: 4px solid __GOLD__;
    border-radius: 20px; padding: 12px 22px 22px; margin-top: 8px;
}
/* Keep labels readable if Streamlit itself is running its dark theme */
.stMain [data-testid="stWidgetLabel"] p,
.stMain [data-testid="stCheckbox"] p,
.stMain [data-testid="stMetric"] *,
.stMain [data-testid="stCaptionContainer"] p { color: __TEXT__ !important; }
.db-section { font-size: 22px; font-weight: 800; color: __TEXT__; margin: 30px 0 4px 0; }
.db-note { font-size: 12.5px; color: #5C6B66; }
</style>
"""
st.markdown(
    CSS.replace("__FOREST__", FOREST).replace("__GOLD__", GOLD).replace("__TEXT__", TEXT),
    unsafe_allow_html=True,
)


# =========================================================
# SMALL HELPERS
# =========================================================
def esc(value):
    return html.escape(str(value), quote=True)


def flat(markup):
    """Collapse HTML to one line so Markdown never treats it as a code block."""
    return " ".join(line.strip() for line in markup.splitlines() if line.strip())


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


def page_exists(candidates):
    return any((PROJECT_ROOT / c).is_file() for c in candidates)


def go_to(candidates, label, state=None):
    """Open the first page file that exists; never invent a path."""
    for candidate in candidates:
        if (PROJECT_ROOT / candidate).is_file():
            for key, value in (state or {}).items():
                ss[key] = value
            try:
                st.switch_page(candidate)
            except Exception:
                st.warning(f"The {label} page could not be opened.")
            return
    st.warning(f"The {label} page was not found in this project.")


def nav_button(candidates, label, key, state=None, icon=None, container=None):
    """Navigation button that is disabled (not faked) if the page is missing."""
    exists = page_exists(candidates)
    clicked = st.button(
        label,
        key=key,
        icon=icon,
        use_container_width=True,
        disabled=not exists,
        help=None if exists else "This page is not available in the project.",
    )
    if clicked:
        go_to(candidates, label, state)


def relative_time(stamp):
    try:
        then = pd.Timestamp(stamp)
        seconds = (pd.Timestamp.now() - then).total_seconds()
    except Exception:
        return ""
    if seconds < 0:
        return ""
    if seconds < 60:
        return "just now"
    if seconds < 3600:
        return f"{int(seconds // 60)} min ago"
    if seconds < 86400:
        return f"{int(seconds // 3600)}h ago"
    return f"{int(seconds // 86400)}d ago"


# =========================================================
# USER
# =========================================================
user = ss.get("user")
if not isinstance(user, dict):
    user = {}
display_name = (
    user.get("full_name")
    or user.get("username")
    or ss.get("full_name")
    or ss.get("username")
    or "Driver"
)
first_name = str(display_name).strip().split()[0] if str(display_name).strip() else "Driver"

# =========================================================
# VEHICLE DATA (the same loader every other page uses)
# =========================================================
raw, _data_path, _data_error = load_dataset("used")
cols = resolve_columns(raw, "used") if raw is not None else {}
cars = None
if raw is not None:
    cars = raw.copy()
    for key in ("price", "km", "year"):
        column = cols.get(key)
        if column and column in cars.columns:
            cars[column] = numeric(cars, column)


def car_facts(index):
    """Name and spec line for a dataset row, or None when it cannot be found."""
    if cars is None or index not in cars.index:
        return None
    row = cars.loc[index]
    if isinstance(row, pd.DataFrame):
        row = row.iloc[0]

    def get(key):
        column = cols.get(key)
        return row[column] if column and column in cars.columns else None

    name = clean_text(get("name")) or clean_text(get("brand")) or f"Vehicle {index}"
    parts = []
    year = pd.to_numeric(get("year"), errors="coerce")
    if pd.notna(year):
        parts.append(str(int(year)))
    km = pd.to_numeric(get("km"), errors="coerce")
    if pd.notna(km):
        parts.append(f"{int(km):,} km")
    fuel = clean_text(get("fuel"))
    if fuel:
        parts.append(title_if_plain(fuel))
    return {"name": title_if_plain(name), "specs": " • ".join(parts)}



# =========================================================
# CAR THUMBNAILS: local -> Unsplash API -> default -> illustration
# =========================================================

PLACEHOLDER_SVG = (
    '<svg viewBox="0 0 200 90" aria-hidden="true"><path d="M10 66 L10 50 Q10 44 18 42 L50 36 '
    'L68 16 Q72 12 80 12 L130 12 Q140 12 146 20 L160 38 L186 44 Q192 46 192 54 L192 66 Z" '
    f'fill="{FOREST}"/><path d="M76 20 L128 20 L142 38 L62 40 Z" fill="{GOLD}"/>'
    '<circle cx="52" cy="68" r="14" fill="#202A27"/><circle cx="150" cy="68" r="14" fill="#202A27"/></svg>'
)


def norm_key(text):
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")


def add_unsplash_tracking(url):
    if not url:
        return ""
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}utm_source=ai_autoinsight&utm_medium=referral"


@st.cache_data(ttl=3600, show_spinner=False)
def find_online_car_image(model_name, access_key):
    """Find a car photo using the same Unsplash API as Browse Cars."""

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
                "car", "cars", "automobile", "vehicle", "used", "new"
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
                    if re.search(rf"\b{re.escape(word)}\b", metadata)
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
    """Register an image download with Unsplash when required."""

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
def image_to_data_uri(path_str, max_size, mtime):
    """Resize a local image and return it as a data URI."""

    try:
        from PIL import Image

        with Image.open(path_str) as img:
            img = img.convert("RGB")
            img.thumbnail(max_size)

            buffer = io.BytesIO()
            img.save(buffer, "JPEG", quality=82)
            data = buffer.getvalue()

    except Exception:
        data = Path(path_str).read_bytes()

    return "data:image/jpeg;base64," + base64.b64encode(data).decode()


@st.cache_data(show_spinner=False)
def local_image_index(signature):
    index = {}

    if IMAGE_DIR.is_dir():
        for file in IMAGE_DIR.iterdir():
            if file.is_file() and file.suffix.lower() in IMAGE_EXTENSIONS:
                index.setdefault(norm_key(file.stem), str(file))

    return index


def thumb_html(name):
    """Return a real car thumbnail, with the existing fallback preserved."""

    try:
        signature = IMAGE_DIR.stat().st_mtime if IMAGE_DIR.is_dir() else 0
        index = local_image_index(signature)

        key = norm_key(name)
        path = index.get(key)

        # Try matching a local image using part of the car name.
        if not path:
            tokens = key.split("_")

            for file_key, file_path in index.items():
                parts = file_key.split("_")

                if file_key != "default_car" and any(
                    tokens[i:i + len(parts)] == parts
                    for i in range(len(tokens))
                ):
                    path = file_path
                    break

        # 1. Exact local car image.
        if path:
            uri = image_to_data_uri(
                path,
                (360, 260),
                Path(path).stat().st_mtime,
            )

            return (
                f'<div class="db-thumb">'
                f'<img src="{uri}" alt="{esc(name)}">'
                f'</div>'
            )

        # 2. Unsplash API image.
        online = find_online_car_image(name, UNSPLASH_ACCESS_KEY)

        if online:
            track_unsplash_use(online)

            image_url = esc(online["source"])
            photographer = esc(online["photographer"])
            photographer_url = esc(online["photographer_url"])
            unsplash_url = esc(online["unsplash_url"])

            credit = (
                f'<a href="{photographer_url}" target="_blank" '
                f'rel="noopener noreferrer">{photographer}</a> · '
                f'<a href="{unsplash_url}" target="_blank" '
                f'rel="noopener noreferrer">Unsplash</a>'
            )

            return (
                f'<div class="db-thumb">'
                f'<img src="{image_url}" alt="{esc(name)}" loading="lazy">'
                f'<span class="db-photo-credit">{credit}</span>'
                f'</div>'
            )

        # 3. Default local image.
        default_path = index.get("default_car")

        if default_path:
            uri = image_to_data_uri(
                default_path,
                (360, 260),
                Path(default_path).stat().st_mtime,
            )

            return (
                f'<div class="db-thumb">'
                f'<img src="{uri}" alt="Car">'
                f'</div>'
            )

    except Exception:
        pass

    # 4. Existing branded illustration.
    return f'<div class="db-thumb">{PLACEHOLDER_SVG}</div>'



def item_html(name, specs, chip_text, chip_class, chip_icon):
    return flat(
        f"""
        <div class="db-item">
            {thumb_html(name)}
            <div>
                <div class="db-name">{esc(name)}</div>
                <div class="db-spec">{esc(specs)}</div>
                <span class="db-chip {chip_class}">{chip_icon}{esc(chip_text)}</span>
            </div>
        </div>
        """
    )


CLOCK_ICON = (
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" '
    'stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>'
)
HEART_ICON = (
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">'
    '<path d="M12 21s-7-4.6-9.3-9.1C1.1 8.7 3 5 6.5 5c2 0 3.6 1.2 5.5 3 1.9-1.8 3.5-3 5.5-3 3.5 0 '
    '5.4 3.7 3.8 6.9C19 16.4 12 21 12 21z"/></svg>'
)

# =========================================================
# REAL ACTIVITY FROM THE SESSION
# =========================================================
# Saved cars: Browse Cars wishlist only.
saved_ids = []

for item in (ss.get("browse_shortlist") or []):
    try:
        index = int(item)
    except (TypeError, ValueError):
        continue

    if index not in saved_ids and car_facts(index) is not None:
        saved_ids.append(index)

saved_ids = list(reversed(saved_ids))

# Price checks made on Price Intelligence (newest first, one row per car).
history = ss.get("prediction_history")
history = history if isinstance(history, list) else []
activity = []
seen = set()
for entry in reversed(history):
    if not isinstance(entry, dict) or entry.get("record_index") is None:
        continue
    try:
        record = int(entry["record_index"])
    except (TypeError, ValueError):
        continue
    if record in seen:
        continue
    seen.add(record)
    activity.append({"record": record, "stamp": entry.get("timestamp"), "fallback": entry.get("car_name")})

# The car currently open in Price Intelligence / Car Care, if not already listed.
try:
    current = int(ss.get("selected_car_record"))
except (TypeError, ValueError):
    current = None
if current is not None and current not in seen and car_facts(current) is not None:
    activity.insert(0, {"record": current, "stamp": None, "fallback": None, "current": True})

compare_ids = []
for item in ss.get("cmp_pick") or []:
    try:
        compare_ids.append(int(item))
    except (TypeError, ValueError):
        continue

# =========================================================
# HERO
# =========================================================
def icon_svg(path, color=FOREST):
    return (
        f'<svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>'
    )


TILES = [
    ("Recently Viewed", len(activity), icon_svg('<path d="M5 16l1.5-5h11L19 16"/><path d="M3 16h18v3H3z"/><circle cx="7.5" cy="19.5" r="1"/><circle cx="16.5" cy="19.5" r="1"/>')),
    ("Saved Cars", len(saved_ids), icon_svg('<path d="M12 21s-7-4.6-9.3-9.1C1.1 8.7 3 5 6.5 5c2 0 3.6 1.2 5.5 3 1.9-1.8 3.5-3 5.5-3 3.5 0 5.4 3.7 3.8 6.9C19 16.4 12 21 12 21z"/>', "#B8975A")),
    ("Price Checks", len(seen), icon_svg('<path d="M5 20V10M12 20V4M19 20v-7"/>')),
    ("Compare List", len(compare_ids), icon_svg('<path d="M12 4v16M7 20h10M5 7h14M5 7l-3 7h6zM19 7l-3 7h6z"/>', "#B8975A")),
]

hero_style = ""
art_html = ""
hero_path = None
try:
    hero_path = find_hero_image()
except Exception:
    hero_path = None

if hero_path:
    try:
        uri = image_to_data_uri(str(hero_path), (1600, 900), Path(hero_path).stat().st_mtime)
        hero_style = (
            f'background-image: linear-gradient(100deg, {FOREST} 0%, {FOREST} 34%, '
            f'rgba(6,78,67,.55) 58%, rgba(6,78,67,.08) 100%), url({uri});'
        )
    except Exception:
        hero_path = None

if not hero_path:
    # Branded illustration instead of a photo (no image file in the project).
    hero_style = f"background-image: linear-gradient(110deg, {FOREST} 0%, #0A6355 70%, #0E7767 100%);"
    art_html = (
        '<div class="db-art"><svg viewBox="0 0 520 260" role="img" aria-label="Car illustration">'
        '<ellipse cx="260" cy="226" rx="220" ry="12" fill="rgba(0,0,0,.3)"/>'
        '<path d="M30 200 L30 170 Q30 154 52 150 L130 138 L180 92 Q196 78 222 78 L330 78 Q356 78 374 96 '
        'L412 138 L470 148 Q494 152 494 176 L494 200 Z" fill="#F4F1E8"/>'
        '<path d="M190 100 L224 88 L270 88 L270 138 L160 142 Z" fill="#0B6354"/>'
        '<path d="M280 88 L328 88 Q344 90 356 106 L384 138 L280 138 Z" fill="#0B6354"/>'
        f'<path d="M30 176 H494" stroke="{GOLD}" stroke-width="4"/>'
        '<circle cx="128" cy="204" r="34" fill="#0E2622"/>'
        f'<circle cx="128" cy="204" r="20" fill="{GOLD}"/><circle cx="128" cy="204" r="7" fill="#0E2622"/>'
        '<circle cx="398" cy="204" r="34" fill="#0E2622"/>'
        f'<circle cx="398" cy="204" r="20" fill="{GOLD}"/><circle cx="398" cy="204" r="7" fill="#0E2622"/>'
        "</svg></div>"
    )

tiles_html = "".join(
    f'<div class="db-tile">{icon}<div><div class="n">{count}</div><div class="l">{esc(label)}</div></div></div>'
    for label, count, icon in TILES
)

st.markdown(
    flat(
        f"""
        <div class="db-hero" style="{hero_style}">
            <h1>Welcome back, {esc(first_name)}!</h1>
            <p class="db-sub">Let's find your perfect car journey together.</p>
            <div class="db-tiles">{tiles_html}</div>
            {art_html}
            <div class="db-tag">Drive Smarter.<br>Buy Better.</div>
        </div>
        """
    ),
    unsafe_allow_html=True,
)

# =========================================================
# THREE CARDS: RECENT ACTIVITY | FAVOURITE CARS | QUICK ACTIONS
# =========================================================
col_activity, col_saved, col_quick = st.columns([1.15, 1.15, 1], gap="medium")


def card_header(title_html, all_key, all_candidates, all_label, state=None):
    head_left, head_right = st.columns([2.2, 1], vertical_alignment="center")
    with head_left:
        st.markdown(f'<div class="db-title">{title_html}</div>', unsafe_allow_html=True)
    with head_right:
        with st.container(key=f"db_all_{all_key}"):
            if st.button("View All →", key=f"db_all_btn_{all_key}", use_container_width=True,
                         disabled=not page_exists(all_candidates)):
                go_to(all_candidates, all_label, state)


def empty_card(headline, message, button_label, key):
    st.markdown(
        f'<div class="db-empty"><b>{esc(headline)}</b>{esc(message)}</div>', unsafe_allow_html=True
    )
    nav_button(BROWSE_PAGES, button_label, key)


# ---- Recent activity ----
with col_activity:
    with st.container(key="db_card_activity"):
        card_header("Your Recent Activity", "activity", PRICE_PAGES, "Price Intelligence")
        shown = 0
        for entry in activity:
            facts = car_facts(entry["record"])
            if facts is None:
                continue
            if entry.get("current"):
                chip = "Currently exploring"
            else:
                when = relative_time(entry["stamp"]) if entry.get("stamp") else ""
                chip = f"Price checked {when}".strip()
            text_col, btn_col = st.columns([3.4, 1.3], vertical_alignment="center")
            with text_col:
                st.markdown(item_html(facts["name"], facts["specs"], chip, "", CLOCK_ICON), unsafe_allow_html=True)
            with btn_col:
                with st.container(key=f"db_open_act_{entry['record']}"):
                    if st.button("Open", key=f"db_act_btn_{entry['record']}", use_container_width=True,
                                 disabled=not page_exists(PRICE_PAGES)):
                        go_to(PRICE_PAGES, "Price Intelligence", {"selected_car_record": entry["record"]})
            shown += 1
            if shown == SHOWN_PER_CARD:
                break
        if shown == 0:
            empty_card(
                "No activity yet",
                "Check a car's price and it will appear here.",
                "Browse Cars",
                "db_empty_activity",
            )

# ---- Favourite cars ----
with col_saved:
    with st.container(key="db_card_saved"):
        card_header("Your Favourite Cars", "saved", BROWSE_PAGES, "Browse Cars", {"browse_show_saved": True})
        shown = 0
        for record in saved_ids:
            facts = car_facts(record)
            if facts is None:
                continue
            text_col, btn_col = st.columns([3.4, 1.3], vertical_alignment="center")
            with text_col:
                st.markdown(item_html(facts["name"], facts["specs"], "Saved", "saved", HEART_ICON), unsafe_allow_html=True)
            with btn_col:
                with st.container(key=f"db_open_fav_{record}"):
                    if st.button("Check Price", key=f"db_fav_btn_{record}", use_container_width=True,
                                 disabled=not page_exists(PRICE_PAGES)):
                        go_to(PRICE_PAGES, "Price Intelligence", {"selected_car_record": record})
            shown += 1
            if shown == SHOWN_PER_CARD:
                break
        if shown == 0:
            empty_card(
                "No saved cars yet",
                "Tap the heart on a car in Browse Cars and it will be saved here.",
                "Browse Cars",
                "db_empty_saved",
            )
        if cars is None:
            st.caption("Car details are temporarily unavailable.")

# ---- Quick actions ----
with col_quick:
    with st.container(key="db_card_quick"):
        st.markdown(
            '<div class="db-title"><svg width="22" height="22" viewBox="0 0 24 24" fill="#D9BC82" '
            'stroke="#B8975A" stroke-width="1.5" stroke-linejoin="round" aria-hidden="true">'
            '<path d="M13 2L4.5 13.5H11L10 22l9-12h-6.5z"/></svg>Quick Actions</div>',
            unsafe_allow_html=True,
        )

        st.write("")

        # Carry the currently selected car to relevant pages, if available.
        carry = {"selected_car_record": current} if current is not None else None

        advisor_state = None

        if current is not None and car_facts(current) is not None:
            facts = car_facts(current)
            advisor_state = {
                "ai_autoinsight_selected_car": {
                    "car_name": facts["name"]
                }
            }
            advisor_state.update(carry or {})

        # Define actions for every user, whether a car is selected or not.
        actions = [
            ("Browse Cars", BROWSE_PAGES, ":material/directions_car:", None),
            ("Check Car Price", PRICE_PAGES, ":material/sell:", carry),
            ("Compare Cars", COMPARE_PAGES, ":material/balance:", None),
            ("AI Car Advisor", ADVISOR_PAGES, ":material/forum:", advisor_state),
            ("Car Care", CARE_PAGES, ":material/build:", carry),
            ("EV & Fuel Explorer", EV_PAGES, ":material/bolt:", None),
        ]

        for start in range(0, len(actions), 2):
            pair = st.columns(2, gap="small", vertical_alignment="center")

            for box, (label, pages, icon, state) in zip(
                pair, actions[start:start + 2]
            ):
                with box:
                    with st.container(key=f"db_qa_{norm_key(label)}"):
                        nav_button(
                            pages,
                            label,
                            f"db_qa_btn_{norm_key(label)}",
                            state,
                            icon=icon,
                        )
# =========================================================
# KEPT FROM THE PREVIOUS DASHBOARD: CHECKLIST AND COST PLANNER
# =========================================================
st.markdown('<div class="db-section">Your car-buying toolkit</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="db-note">Two practical helpers. Your ticks and inputs are kept for this session.</div>',
    unsafe_allow_html=True,
)

CHECKLIST = [
    "Check service history",
    "Inspect accident and repair history",
    "Verify RC and insurance documents",
    "Inspect tyres, brakes and lights",
    "Take a proper test drive",
    "Arrange an independent inspection",
]


def reset_checklist():
    for i in range(len(CHECKLIST)):
        ss[f"db_check_{i}"] = False


with st.container(key="db_toolkit"):
    tab_check, tab_cost = st.tabs(["Pre-purchase checklist", "Driving cost planner"])

    with tab_check:
        left, right = st.columns([1.3, 0.7], gap="large")
        with left:
            for i, item in enumerate(CHECKLIST):
                st.checkbox(item, key=f"db_check_{i}")
        with right:
            done = sum(bool(ss.get(f"db_check_{i}", False)) for i in range(len(CHECKLIST)))
            st.metric("Your progress", f"{done}/{len(CHECKLIST)}")
            st.progress(done / len(CHECKLIST))
            st.caption(
                "Good start. Keep going before you decide."
                if done < len(CHECKLIST)
                else "All items ticked. Verify each one in person before you pay."
            )
            st.button("Reset checklist", key="db_reset_checklist", on_click=reset_checklist, use_container_width=True)

    with tab_cost:
        cost_left, cost_right = st.columns([1.05, 1], gap="large")
        with cost_left:
            daily_km = st.slider("How far do you drive each day?", 5, 150, 30, 5, key="db_daily_km")
            days_month = st.slider("Driving days per month", 10, 31, 26, key="db_days_month")
            st.caption("Enter your own fuel and electricity rates for a more useful estimate.")
            rate_a, rate_b = st.columns(2)
            fuel_rate = rate_a.number_input("Petrol / diesel price (₹ per litre)", 1.0, 300.0, 100.0, 1.0, key="db_fuel_rate")
            mileage = rate_b.number_input("Fuel-car mileage (km per litre)", 1.0, 100.0, 15.0, 0.5, key="db_mileage")
            electricity_rate = rate_a.number_input("Electricity rate (₹ per kWh)", 1.0, 100.0, 8.0, 0.5, key="db_electricity_rate")
            ev_efficiency = rate_b.number_input("EV energy use (kWh per 100 km)", 1.0, 60.0, 15.0, 0.5, key="db_ev_efficiency")
        with cost_right:
            monthly_km = daily_km * days_month
            fuel_monthly = monthly_km / max(mileage, 1) * fuel_rate
            ev_monthly = monthly_km * ev_efficiency / 100 * electricity_rate
            difference = fuel_monthly - ev_monthly
            if difference > 0:
                summary = f"Under these assumptions, the EV's energy cost is lower by ₹{difference:,.0f} per month."
            elif difference < 0:
                summary = f"Under these assumptions, the EV's energy cost is higher by ₹{abs(difference):,.0f} per month."
            else:
                summary = "Both options have the same estimated monthly energy cost."
            c1, c2 = st.columns(2)
            c1.metric("Fuel car, per month", f"₹{fuel_monthly:,.0f}")
            c2.metric("EV, per month", f"₹{ev_monthly:,.0f}")
            st.info(summary)
            st.caption(
                "Estimates include fuel or electricity only. Actual costs vary with driving "
                "conditions, efficiency and local energy prices."
            )

st.caption(
    "Saved cars and price checks are kept for your current browser session. "
    "Prices come from the project's dataset and are not live dealer listings."
)

footer()