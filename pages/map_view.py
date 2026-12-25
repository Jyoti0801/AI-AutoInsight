
"""
AI-AutoInsight | Nearby Insights (Map View) page
File: pages/map_view.py

Automotive Location Discovery System:
    FIND A CAR  ->  CHECK A CAR  ->  MAINTAIN A CAR

Data sources:
    Nominatim   - Geocoding / reverse geocoding
    Overpass    - Nearby automotive places from OpenStreetMap
    OSM tiles   - Plotly open-street-map

Optional:
    pip install streamlit-geolocation
"""

import html
import math
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote
from database.nebula import footer

import plotly.graph_objects as go
import requests
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

from database.nebula import (
    empty_state,
    inject_theme,
    require_login,
    top_nav,
)

try:
    from streamlit_geolocation import streamlit_geolocation
except ImportError:
    streamlit_geolocation = None


# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="Nearby Insights | AI-AutoInsight",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.session_state["active_page"] = "Nearby Insights"
top_nav(active="Nearby Insights")
inject_theme()
require_login()


# =========================================================
# CONSTANTS
# =========================================================

GREEN = "#064E43"
GOLD = "#D9BC82"
SOFT_GREEN = "#D7EBE0"

USER_AGENT = "AI-AutoInsight/1.0 (MCA academic project)"
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "en",
}

NOMINATIM_URL = "https://nominatim.openstreetmap.org"

OVERPASS_URLS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
)

REQUEST_TIMEOUT = 12
OVERPASS_TIMEOUT = 30
MAX_RESULTS = 60

RADIUS_OPTIONS = [2, 5, 10, 20]

BASE_ZOOM = {
    2: 13.2,
    5: 12.0,
    10: 11.0,
    20: 10.0,
}


# =========================================================
# PURPOSES
# =========================================================

PURPOSES = {
    "find": {
        "label": "Find a Car",
        "icon": "⌕",
        "desc": "Discover used-car dealerships and showrooms near you.",
        "stage": "Discover",
    },
    "check": {
        "label": "Check a Car",
        "icon": "✔",
        "desc": "Find inspection centres and mechanics before you buy.",
        "stage": "Inspect",
    },
    "care": {
        "label": "Maintain a Car",
        "icon": "⚙",
        "desc": "Service, fuel, charging, wash, tyres and batteries.",
        "stage": "Care",
    },
}


# =========================================================
# SUBCATEGORIES
#
# Structure:
# key: (label, purpose, marker_colour, Overpass selectors)
#
# "authorized" is retained as a key for backward-compatible
# context handoff, but it no longer claims official approval.
# =========================================================

SUBCATEGORIES = {
    "dealer": (
        "Dealerships",
        "find",
        "#064E43",
        ['["shop"="car"]'],
    ),

    "showroom": (
        "Showrooms",
        "find",
        "#087A65",
        ['["shop"="car"]'],
    ),

    "authorized": (
        "Brand/Operator Listed",
        "find",
        "#8A6D3B",
        ['["shop"="car"]'],
    ),

    "inspect": (
        "Inspection Centres",
        "check",
        "#064E43",
        [
            '["amenity"="vehicle_inspection"]',
            '["shop"="car_repair"]["service:vehicle:inspection"="yes"]',
            '["shop"="car_repair"]["name"~"inspect|evaluat|check",i]',
        ],
    ),

    "mechanic": (
        "Mechanics",
        "check",
        "#3F8F7B",
        ['["shop"="car_repair"]'],
    ),

    "diagnostic": (
        "Diagnostics",
        "check",
        "#8A6D3B",
        [
            '["shop"="car_repair"]["service:vehicle:diagnostics"="yes"]',
            '["shop"="car_repair"]["name"~"diagnos|scan",i]',
        ],
    ),

    "service": (
        "Service Centres",
        "care",
        "#064E43",
        ['["shop"="car_repair"]'],
    ),

    "repair": (
        "Repair Shops",
        "care",
        "#3F8F7B",
        ['["shop"="car_repair"]'],
    ),

    "fuel": (
        "Fuel Stations",
        "care",
        "#B5873A",
        ['["amenity"="fuel"]'],
    ),

    "ev": (
        "EV Charging",
        "care",
        "#087A65",
        ['["amenity"="charging_station"]'],
    ),

    "wash": (
        "Car Wash",
        "care",
        "#5E8FA8",
        [
            '["amenity"="car_wash"]',
            '["shop"="car_wash"]',
        ],
    ),

    "tyrebat": (
        "Tyre & Battery",
        "care",
        "#6B6B6B",
        [
            '["shop"="tyres"]',
            '["shop"="battery"]',
            '["service:vehicle:tyres"="yes"]',
            '["service:vehicle:batteries"="yes"]',
        ],
    ),
}


def subs_for(purpose):
    return [
        key
        for key, value in SUBCATEGORIES.items()
        if value[1] == purpose
    ]


# =========================================================
# SMALL HELPERS
# =========================================================

def esc(value):
    return html.escape(str(value or ""))


def haversine_km(lat1, lon1, lat2, lon2):
    """Calculate straight-line distance in kilometres."""

    radius = 6371.0088

    p1 = math.radians(lat1)
    p2 = math.radians(lat2)

    dphi = p2 - p1
    dlmb = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(p1)
        * math.cos(p2)
        * math.sin(dlmb / 2) ** 2
    )

    return 2 * radius * math.asin(math.sqrt(a))


def fmt_distance(km):
    return (
        f"{km * 1000:,.0f} m"
        if km < 1
        else f"{km:.1f} km"
    )


def directions_url(lat, lon, origin=None):
    url = (
        "https://www.google.com/maps/dir/"
        f"?api=1&destination={lat},{lon}&travelmode=driving"
    )

    if origin:
        url += (
            f"&origin={origin['lat']},{origin['lon']}"
        )

    return url


def tel_url(phone):
    cleaned = re.sub(
        r"[^\d+]",
        "",
        str(phone).split(";")[0],
    )

    return f"tel:{cleaned}" if cleaned else ""


def web_url(site):
    site = str(site or "").strip()

    if not site:
        return ""

    if site.lower().startswith(("http://", "https://")):
        return site

    return f"https://{site}"


def valid_coordinates(lat, lon):
    try:
        lat = float(lat)
        lon = float(lon)

        return (
            math.isfinite(lat)
            and math.isfinite(lon)
            and -90 <= lat <= 90
            and -180 <= lon <= 180
        )

    except (TypeError, ValueError):
        return False


# =========================================================
# GEOCODING - NOMINATIM
# =========================================================

class ServiceError(Exception):
    """Network, rate-limit or external service error."""


_last_nominatim_call = [0.0]


def _throttle_nominatim():
    """
    Respect Nominatim's public usage policy.
    Maximum approximately one request per second
    within this application process.
    """

    wait = 1.1 - (
        time.time() - _last_nominatim_call[0]
    )

    if wait > 0:
        time.sleep(wait)

    _last_nominatim_call[0] = time.time()


@st.cache_data(ttl=86400, show_spinner=False)
def geocode(query):
    """Find up to five matching locations."""

    _throttle_nominatim()

    try:
        response = requests.get(
            f"{NOMINATIM_URL}/search",
            params={
                "q": query,
                "format": "jsonv2",
                "limit": 5,
            },
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
        )

    except requests.RequestException as err:
        raise ServiceError(
            "Could not reach the location search service."
        ) from err

    if response.status_code == 429:
        raise ServiceError(
            "Location search is rate-limited. Please wait and retry."
        )

    if response.status_code != 200:
        raise ServiceError(
            f"Location search failed (HTTP {response.status_code})."
        )

    try:
        data = response.json()
    except ValueError as err:
        raise ServiceError(
            "Invalid response from the location search service."
        ) from err

    results = []

    for item in data:
        try:
            lat = float(item["lat"])
            lon = float(item["lon"])

            if not valid_coordinates(lat, lon):
                continue

            results.append({
                "lat": lat,
                "lon": lon,
                "label": item.get("display_name", query),
            })

        except (KeyError, TypeError, ValueError):
            continue

    return results


@st.cache_data(ttl=86400, show_spinner=False)
def reverse_geocode(lat, lon):
    """Convert coordinates into a readable address."""

    _throttle_nominatim()

    try:
        response = requests.get(
            f"{NOMINATIM_URL}/reverse",
            params={
                "lat": lat,
                "lon": lon,
                "format": "jsonv2",
                "zoom": 14,
            },
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
        )

    except requests.RequestException as err:
        raise ServiceError(
            "Could not identify the current location."
        ) from err

    if response.status_code == 429:
        raise ServiceError(
            "Location service is temporarily rate-limited."
        )

    if response.status_code != 200:
        raise ServiceError(
            "Could not identify the current location."
        )

    try:
        return response.json().get("display_name") or ""

    except ValueError as err:
        raise ServiceError(
            "Invalid response from the location service."
        ) from err


# =========================================================
# NEARBY SEARCH - OVERPASS
# =========================================================

def build_query(lat, lon, radius_m, sub_keys):
    selectors = []

    for key in sub_keys:
        if key not in SUBCATEGORIES:
            continue

        for selector in SUBCATEGORIES[key][3]:
            if selector not in selectors:
                selectors.append(selector)

    if not selectors:
        raise ServiceError(
            "No valid categories were selected."
        )

    body = "".join(
        f"nwr{selector}(around:{radius_m},{lat},{lon});"
        for selector in selectors
    )

    return (
        f"[out:json][timeout:{OVERPASS_TIMEOUT}];"
        f"({body});"
        "out center tags 400;"
    )


@st.cache_data(ttl=1800, show_spinner=False)
def overpass_search(lat, lon, radius_km, sub_keys):
    """Search nearby OSM elements. Results are cached for 30 minutes."""

    query = build_query(
        lat,
        lon,
        int(radius_km * 1000),
        sub_keys,
    )

    last_error = "unknown error"

    for url in OVERPASS_URLS:

        try:
            response = requests.post(
                url,
                data={"data": query},
                headers=HEADERS,
                timeout=OVERPASS_TIMEOUT + 5,
            )

        except requests.RequestException:
            last_error = "network error"
            continue

        if response.status_code == 200:

            try:
                data = response.json()
                return data.get("elements", [])

            except ValueError:
                last_error = "invalid response"
                continue

        if response.status_code == 429:
            last_error = "rate limit"

        elif response.status_code in (502, 503, 504):
            last_error = "server temporarily unavailable"

        else:
            last_error = f"HTTP {response.status_code}"

    raise ServiceError(
        f"The OpenStreetMap place service is busy ({last_error})."
    )


# =========================================================
# OSM CATEGORY CLASSIFICATION
# =========================================================

def classify(tags):
    """
    Return every category supported by the OSM tags.

    Important:
    Brand/operator information is NOT proof of
    official authorised-dealer status.
    """

    name = (tags.get("name") or "").lower()

    brand = bool(
        tags.get("brand")
        or tags.get("operator")
    )

    found = set()

    # -----------------------------------------------------
    # CAR DEALERS / SHOWROOMS
    # -----------------------------------------------------

    if tags.get("shop") == "car":

        found.add("dealer")

        if brand or "showroom" in name:
            found.add("showroom")

        # Backward-compatible category key.
        # Display label is Brand/Operator Listed.
        if brand:
            found.add("authorized")

    # -----------------------------------------------------
    # CAR REPAIR / SERVICE / INSPECTION
    # -----------------------------------------------------

    if tags.get("shop") == "car_repair":

        found.add("mechanic")
        found.add("repair")

        if (
            brand
            or re.search(r"service|authori", name)
        ):
            found.add("service")

        if (
            tags.get("service:vehicle:inspection") == "yes"
            or re.search(r"inspect|evaluat|check", name)
        ):
            found.add("inspect")

        if (
            tags.get("service:vehicle:diagnostics") == "yes"
            or re.search(r"diagnos|scan", name)
        ):
            found.add("diagnostic")

    if tags.get("amenity") == "vehicle_inspection":
        found.add("inspect")

    # -----------------------------------------------------
    # FUEL / EV
    # -----------------------------------------------------

    if tags.get("amenity") == "fuel":
        found.add("fuel")

    if tags.get("amenity") == "charging_station":
        found.add("ev")

    # -----------------------------------------------------
    # WASH
    # -----------------------------------------------------

    if (
        tags.get("amenity") == "car_wash"
        or tags.get("shop") == "car_wash"
    ):
        found.add("wash")

    # -----------------------------------------------------
    # TYRES / BATTERIES
    # -----------------------------------------------------

    if (
        tags.get("shop") in ("tyres", "battery")
        or tags.get("service:vehicle:tyres") == "yes"
        or tags.get("service:vehicle:batteries") == "yes"
    ):
        found.add("tyrebat")

    return found


def build_address(tags):
    street = " ".join(
        part
        for part in (
            tags.get("addr:housenumber"),
            tags.get("addr:street"),
        )
        if part
    )

    parts = [
        street,
        tags.get("addr:suburb"),
        tags.get("addr:city"),
        tags.get("addr:postcode"),
    ]

    return (
        ", ".join(part for part in parts if part)
        or tags.get("addr:full", "")
    )


def parse_places(elements, origin, wanted_subs):
    """
    Convert OSM elements into unique result cards.

    A single business can match multiple categories.
    It is shown only once, with additional categories
    displayed as secondary tags.
    """

    places = []
    seen = set()

    for element in elements:

        tags = element.get("tags") or {}

        lat = element.get(
            "lat",
            (element.get("center") or {}).get("lat"),
        )

        lon = element.get(
            "lon",
            (element.get("center") or {}).get("lon"),
        )

        if lat is None or lon is None:
            continue

        try:
            lat = float(lat)
            lon = float(lon)
        except (TypeError, ValueError):
            continue

        if not valid_coordinates(lat, lon):
            continue

        place_id = (
            f"{element.get('type')}/{element.get('id')}"
        )

        if place_id in seen:
            continue

        matches = [
            key
            for key in wanted_subs
            if key in classify(tags)
        ]

        if not matches:
            continue

        seen.add(place_id)

        primary = matches[0]
        label = SUBCATEGORIES[primary][0]

        name = (
            tags.get("name")
            or tags.get("brand")
            or tags.get("operator")
            or f"Unnamed ({label})"
        )

        distance = haversine_km(
            origin["lat"],
            origin["lon"],
            lat,
            lon,
        )

        places.append({
            "id": place_id,
            "name": name,
            "sub": primary,
            "category": label,
            "also": [
                SUBCATEGORIES[key][0]
                for key in matches[1:]
            ],
            "lat": lat,
            "lon": lon,
            "address": build_address(tags),
            "phone": (
                tags.get("phone")
                or tags.get("contact:phone")
                or ""
            ),
            "hours": tags.get("opening_hours", ""),
            "website": (
                tags.get("website")
                or tags.get("contact:website")
                or ""
            ),
            "brand": tags.get("brand") or "",
            "pre_owned": tags.get("second_hand") in (
                "yes",
                "only",
            ),
            "distance": distance,
        })

    places.sort(
        key=lambda place: place["distance"]
    )

    return places[:MAX_RESULTS]


# =========================================================
# SESSION STATE
# =========================================================

ss = st.session_state

ss.setdefault("mv_purpose", "find")
ss.setdefault("mv_loc", None)
ss.setdefault("mv_radius", 5)
ss.setdefault("mv_selected", None)
ss.setdefault("mv_zoom_delta", 0.0)
ss.setdefault("mv_candidates", [])
ss.setdefault("mv_geo_open", False)
ss.setdefault("mv_last_event", None)
ss.setdefault("mv_last_geo", None)
ss.setdefault("mv_notice", None)


def reset_view():
    ss["mv_selected"] = None
    ss["mv_zoom_delta"] = 0.0
    ss["mv_last_event"] = None


def set_location(location):
    ss["mv_loc"] = location
    reset_view()


def pick_candidate():
    index = ss.get("mv_pick_idx", 0)
    candidates = ss.get("mv_candidates", [])

    if 0 <= index < len(candidates):
        set_location(candidates[index])


def search_location(query):
    """Geocode a typed location."""

    query = (query or "").strip()

    if not query:
        ss["mv_notice"] = (
            "warning",
            "Type a city, area or locality to search.",
        )
        return

    try:
        results = geocode(query)

    except ServiceError as err:
        ss["mv_notice"] = ("error", str(err))
        return

    if not results:
        ss["mv_notice"] = (
            "warning",
            f'No location found for "{query}". Try a nearby city or a fuller name.',
        )
        return

    ss["mv_candidates"] = results
    ss["mv_pick_idx"] = 0

    set_location(results[0])

    ss["mv_notice"] = None


# =========================================================
# CONTEXT HANDOFF FROM OTHER PAGES
# =========================================================


def apply_map_context(context):
    """Accept location and selected vehicle context from other pages."""

    if not isinstance(context, dict):
        return

    purpose = context.get("purpose")
    sub = context.get("sub")

    if purpose in PURPOSES:
        ss["mv_purpose"] = purpose
        ss.pop(f"mv_subs_{purpose}", None)

        if (
            sub in SUBCATEGORIES
            and SUBCATEGORIES[sub][1] == purpose
        ):
            ss[f"mv_subs_{purpose}"] = [sub]

    # Preserve selected vehicle information.
    ss["mv_vehicle_context"] = {
        "name": (
            context.get("selected_ev_name")
            or context.get("selected_car_name")
            or ""
        ),
        "type": (
            "Electric Vehicle"
            if context.get("selected_ev_name")
            else "Vehicle"
        ),
        "index": (
            context.get("selected_ev_index")
            if context.get("selected_ev_index") is not None
            else context.get("selected_car_record")
        ),
    }

    reset_view()

    location = context.get("location")

    # 1. Location dictionary
    if isinstance(location, dict):
        lat = location.get("lat")
        lon = location.get("lon")

        if valid_coordinates(lat, lon):
            lat = float(lat)
            lon = float(lon)

            label = (
                location.get("label")
                or context.get("label")
                or "Selected vehicle location"
            )

            set_location({
                "lat": lat,
                "lon": lon,
                "label": str(label),
            })

            ss["mv_query"] = str(label)
            ss["mv_candidates"] = []
            ss["mv_notice"] = None
            return

    # 2. Direct coordinates
    lat = context.get("lat")
    lon = context.get("lon")

    if valid_coordinates(lat, lon):
        lat = float(lat)
        lon = float(lon)

        label = context.get("label") or "Selected vehicle location"

        set_location({
            "lat": lat,
            "lon": lon,
            "label": str(label),
        })

        ss["mv_query"] = str(label)
        ss["mv_candidates"] = []
        ss["mv_notice"] = None
        return

    # 3. Text location
    location_text = (
        context.get("query")
        or (location if isinstance(location, str) else None)
        or context.get("city")
    )

    if location_text:
        ss["mv_query"] = str(location_text)
        search_location(str(location_text))
    else:
        ss["mv_notice"] = (
            "warning",
            "The selected vehicle has no recorded location. "
            "Search for its city or area to find nearby charging stations."
        )



# Consume the context once.
map_context = ss.pop("map_context", None)

if map_context:
    apply_map_context(map_context)


# =========================================================
# STYLING
# =========================================================

st.markdown(
    f"""
<style>

.mv-hero h1 {{
    font-size:36px;
    font-weight:800;
    margin:6px 0 4px;
    color:var(--nd-text);
}}

.mv-hero p {{
    color:var(--nd-muted);
    font-size:15px;
    margin:0 0 14px;
}}

.mv-loc {{
    display:inline-block;
    background:{SOFT_GREEN};
    color:{GREEN};
    border:1px solid {GOLD};
    border-radius:999px;
    padding:5px 14px;
    font-size:13px;
    font-weight:600;
    margin:4px 0 14px;
}}

.mv-purpose {{
    background:var(--nd-surface);
    border:1.5px solid var(--nd-border);
    border-radius:16px;
    padding:16px 18px;
    box-shadow:0 5px 18px rgba(20,55,42,.05);
    min-height:104px;
}}

.mv-purpose.on {{
    background:{GREEN};
    border-color:{GOLD};
    box-shadow:0 8px 22px rgba(6,78,67,.25);
}}

.mv-purpose .ic {{
    font-size:22px;
    color:{GOLD};
    font-weight:700;
}}

.mv-purpose .tt {{
    font-size:17px;
    font-weight:800;
    color:var(--nd-text);
    margin:2px 0;
}}

.mv-purpose .ds {{
    font-size:13px;
    color:var(--nd-muted);
    line-height:1.45;
}}

.mv-purpose.on .tt {{
    color:#fff;
}}

.mv-purpose.on .ds {{
    color:#DDEBE5;
}}

[class*="st-key-mv-btn-on"] button {{
    background:{GREEN}!important;
    color:{GOLD}!important;
    border:1px solid {GOLD}!important;
    border-radius:11px!important;
    font-weight:700!important;
}}

[class*="st-key-mv-btn-off"] button {{
    background:var(--nd-surface)!important;
    color:{GREEN}!important;
    border:1px solid var(--nd-border)!important;
    border-radius:11px!important;
    font-weight:600!important;
}}

.mv-card {{
    background:var(--nd-surface);
    border:1px solid var(--nd-border);
    border-radius:14px;
    padding:13px 15px 10px;
    margin-bottom:4px;
}}

.mv-card.sel {{
    border:1.5px solid {GOLD};
    background:{SOFT_GREEN};
}}

.mv-card .nm {{
    font-weight:800;
    font-size:15px;
    color:var(--nd-text);
}}

.mv-card .tag {{
    display:inline-block;
    font-size:11px;
    font-weight:700;
    color:{GREEN};
    background:{SOFT_GREEN};
    border-radius:999px;
    padding:2px 9px;
    margin:4px 6px 4px 0;
}}

.mv-card .meta {{
    font-size:13px;
    color:var(--nd-muted);
    line-height:1.55;
}}

.mv-detail {{
    background:var(--nd-surface);
    border:1.5px solid {GOLD};
    border-radius:16px;
    padding:20px 24px;
    box-shadow:0 6px 20px rgba(20,55,42,.06);
}}

.mv-detail h3 {{
    margin:0 0 4px;
    color:var(--nd-text);
    font-size:22px;
    font-weight:800;
}}

.mv-detail .row {{
    font-size:14px;
    color:var(--nd-text);
    margin:6px 0;
}}

.mv-detail .row b {{
    color:{GREEN};
}}

.mv-journey {{
    display:flex;
    flex-wrap:wrap;
    gap:8px;
    align-items:center;
    justify-content:center;
    background:var(--nd-surface);
    border:1px solid var(--nd-border);
    border-radius:16px;
    padding:16px;
}}

.mv-step {{
    background:{SOFT_GREEN};
    color:{GREEN};
    border-radius:999px;
    padding:7px 16px;
    font-size:13px;
    font-weight:700;
}}

.mv-step.hl {{
    background:{GREEN};
    color:{GOLD};
}}

.mv-arrow {{
    color:{GOLD};
    font-weight:800;
}}

.mv-note {{
    font-size:12.5px;
    color:var(--nd-muted);
    margin:6px 0;
}}

</style>
""",
    unsafe_allow_html=True,
)


# =========================================================
# A. PAGE HEADER + LOCATION SEARCH
# =========================================================

st.markdown(
    """
<div class="mv-hero">
    <h1>Explore Nearby</h1>
    <p>
        Discover dealerships, inspection centres and
        automotive services around you.
    </p>
</div>
""",
    unsafe_allow_html=True,
)

search_col, geo_col = st.columns(
    [3.4, 1.2],
    gap="medium",
)

with search_col:

    with st.form("mv_search_form", border=False):

        in_col, btn_col = st.columns([3, 1.1])

        with in_col:

            query_text = st.text_input(
                "Location",
                key="mv_query",
                label_visibility="collapsed",
                placeholder=(
                    "Enter a city, area or locality "
                    "(e.g. Satellite, Ahmedabad)"
                ),
            )

        with btn_col:

            submitted = st.form_submit_button(
                "Find Nearby  →",
                use_container_width=True,
            )

    if submitted:
        search_location(query_text)


with geo_col:

    with st.container(key="mv-btn-off-geo"):

        if st.button(
            "◎  Use My Location",
            use_container_width=True,
            key="mv_geo_btn",
        ):
            ss["mv_geo_open"] = True


# =========================================================
# BROWSER GEOLOCATION
# =========================================================

if ss["mv_geo_open"]:

    if streamlit_geolocation is None:

        st.info(
            "Browser location needs one small package: "
            "`pip install streamlit-geolocation`. "
            "Until then, search by city or area above."
        )

    else:

        st.caption(
            "Click the button below and allow location access "
            "in your browser. If you block it, search by city "
            "or area instead."
        )

        geo = streamlit_geolocation()

        glat = (geo or {}).get("latitude")
        glon = (geo or {}).get("longitude")

        if (
            glat is not None
            and glon is not None
            and valid_coordinates(glat, glon)
        ):

            glat = float(glat)
            glon = float(glon)

            key = (
                round(glat, 5),
                round(glon, 5),
            )

            if ss["mv_last_geo"] != key:

                ss["mv_last_geo"] = key

                try:
                    label = reverse_geocode(
                        round(glat, 4),
                        round(glon, 4),
                    )

                except ServiceError:
                    label = ""

                set_location({
                    "lat": glat,
                    "lon": glon,
                    "label": (
                        label
                        or f"Your location ({glat:.4f}, {glon:.4f})"
                    ),
                })

                ss["mv_candidates"] = []
                ss["mv_notice"] = None
                ss["mv_geo_open"] = False

                st.rerun()

        else:

            st.caption(
                "Waiting for location permission… "
                "If nothing happens, location may be blocked "
                "or unavailable. Use the search box instead."
            )


# =========================================================
# LOCATION MESSAGES
# =========================================================

if ss["mv_notice"]:

    kind, message = ss["mv_notice"]

    if kind == "error":
        st.error(message)
    else:
        st.warning(message)


if len(ss["mv_candidates"]) > 1:

    st.selectbox(
        "Did you mean…",
        range(len(ss["mv_candidates"])),
        format_func=lambda index: (
            ss["mv_candidates"][index]["label"][:110]
        ),
        key="mv_pick_idx",
        on_change=pick_candidate,
    )


loc = ss["mv_loc"]

vehicle_context = ss.get("mv_vehicle_context", {})
vehicle_name = vehicle_context.get("name", "")

if loc and vehicle_name:
    st.success(
        f"Selected EV: {vehicle_name} | "
        f"Charging stations near {loc['label']}"
    )


if loc:

    short = (
        loc["label"]
        if len(loc["label"]) < 90
        else loc["label"][:87] + "…"
    )

    st.markdown(
        f'<span class="mv-loc">'
        f'◎ Searching near: {esc(short)}'
        f'</span>',
        unsafe_allow_html=True,
    )


# =========================================================
# C. THREE PRIMARY DISCOVERY SECTIONS
# =========================================================

def choose_purpose(key):
    ss["mv_purpose"] = key
    reset_view()


p_cols = st.columns(3, gap="medium")

for col, (pkey, pinfo) in zip(
    p_cols,
    PURPOSES.items(),
):

    active = ss["mv_purpose"] == pkey

    with col:

        st.markdown(
            f"""
            <div class="mv-purpose {'on' if active else ''}">
                <div class="ic">{pinfo['icon']}</div>
                <div class="tt">{esc(pinfo['label'])}</div>
                <div class="ds">{esc(pinfo['desc'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container(
            key=f"mv-btn-{'on' if active else 'off'}-{pkey}"
        ):

            st.button(
                "✓ Selected" if active else "Select",
                key=f"mv_pbtn_{pkey}",
                use_container_width=True,
                on_click=choose_purpose,
                args=(pkey,),
            )


purpose = ss["mv_purpose"]


# =========================================================
# D. SUBCATEGORY FILTERS + RADIUS
# =========================================================

purpose_subs = subs_for(purpose)

f_col, r_col = st.columns(
    [4, 1.2],
    gap="medium",
)

with f_col:

    st.caption("Filter by type (leave empty to show all)")

    sub_label = lambda key: SUBCATEGORIES[key][0]

    if hasattr(st, "pills"):

        chosen = st.pills(
            "Categories",
            purpose_subs,
            selection_mode="multi",
            format_func=sub_label,
            key=f"mv_subs_{purpose}",
            label_visibility="collapsed",
        )

    else:

        chosen = st.multiselect(
            "Categories",
            purpose_subs,
            format_func=sub_label,
            key=f"mv_subs_{purpose}",
            label_visibility="collapsed",
        )


with r_col:

    st.caption("Search radius")

    st.selectbox(
        "Radius",
        RADIUS_OPTIONS,
        key="mv_radius",
        format_func=lambda radius: f"{radius} km",
        label_visibility="collapsed",
        on_change=reset_view,
    )


# Empty category selection means all categories.
active_subs = (
    [key for key in purpose_subs if key in (chosen or [])]
    or purpose_subs
)


# =========================================================
# E. LOAD NEARBY PLACES
# =========================================================

places = []
load_error = None

if loc:

    with st.spinner(
        "Searching OpenStreetMap for nearby places…"
    ):

        try:

            elements = overpass_search(
                round(loc["lat"], 3),
                round(loc["lon"], 3),
                ss["mv_radius"],
                tuple(active_subs),
            )

            places = parse_places(
                elements,
                loc,
                active_subs,
            )

        except ServiceError as err:
            load_error = str(err)


by_id = {
    place["id"]: place
    for place in places
}

if ss["mv_selected"] not in by_id:
    ss["mv_selected"] = None

selected = by_id.get(ss["mv_selected"])


def select_place(place_id):
    ss["mv_selected"] = place_id
    ss["mv_last_event"] = place_id


# =========================================================
# F. BUILD INTERACTIVE MAP
# =========================================================

def build_map(places, loc, selected):

    fig = go.Figure()

    # One trace per primary category.
    for sub in active_subs:

        group = [
            place
            for place in places
            if place["sub"] == sub
        ]

        if not group:
            continue

        fig.add_trace(
            go.Scattermapbox(
                lat=[
                    place["lat"]
                    for place in group
                ],
                lon=[
                    place["lon"]
                    for place in group
                ],
                mode="markers",
                name=SUBCATEGORIES[sub][0],
                marker=dict(
                    size=14,
                    color=SUBCATEGORIES[sub][2],
                ),
                customdata=[
                    place["id"]
                    for place in group
                ],
                text=[
                    (
                        f"<b>{esc(place['name'])}</b>"
                        f"<br>{esc(place['category'])}"
                        f"<br>≈ {fmt_distance(place['distance'])}"
                    )
                    for place in group
                ],
                hoverinfo="text",
            )
        )

    # Selected location highlight.
    if selected:

        fig.add_trace(
            go.Scattermapbox(
                lat=[selected["lat"]],
                lon=[selected["lon"]],
                mode="markers",
                name="Selected",
                marker=dict(
                    size=26,
                    color=GOLD,
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

        fig.add_trace(
            go.Scattermapbox(
                lat=[selected["lat"]],
                lon=[selected["lon"]],
                mode="markers",
                marker=dict(
                    size=14,
                    color=GREEN,
                ),
                hoverinfo="skip",
                showlegend=False,
            )
        )

    
    # Search centre / selected EV location.
    if loc:
        vehicle = ss.get("mv_vehicle_context", {})
        vehicle_name = vehicle.get("name", "")

        marker_label = (
            f"EV: {vehicle_name}"
            if vehicle_name
            else "Search Location"
        )

        fig.add_trace(
            go.Scattermapbox(
                lat=[loc["lat"]],
                lon=[loc["lon"]],
                mode="markers+text",
                name="Selected EV Location" if vehicle_name else "Search Location",
                text=[marker_label],
                textposition="top center",
                marker=dict(
                    size=20 if vehicle_name else 16,
                    color="#C0392B" if vehicle_name else "#D9BC82",
                    symbol="star" if vehicle_name else "circle",
                ),
                hovertemplate=(
                    f"<b>{esc(marker_label)}</b><extra></extra>"
                ),
            )
        )


    if selected:

        center = (
            selected["lat"],
            selected["lon"],
        )

        zoom = 15.0

    else:

        center = (
            loc["lat"],
            loc["lon"],
        )

        zoom = BASE_ZOOM.get(
            ss["mv_radius"],
            12.0,
        )

    zoom = max(
        2.0,
        min(
            18.0,
            zoom + ss["mv_zoom_delta"],
        ),
    )

    fig.update_layout(
        mapbox=dict(
            style="open-street-map",
            center=dict(
                lat=center[0],
                lon=center[1],
            ),
            zoom=zoom,
        ),
        margin=dict(
            l=0,
            r=0,
            t=0,
            b=0,
        ),
        height=640,
        legend=dict(
            orientation="h",
            y=0.01,
            x=0.01,
            bgcolor="rgba(255,255,255,.88)",
            bordercolor="#E2E9E1",
            borderwidth=1,
            font=dict(size=11),
        ),
        clickmode="event+select",
        uirevision=(
            f"{loc['lat']}{loc['lon']}"
            f"{ss['mv_selected']}"
            f"{ss['mv_zoom_delta']}"
            f"{ss['mv_purpose']}"
        ),
    )

    return fig


# =========================================================
# MAP + RESULTS
# =========================================================

st.write("")

if not loc:

    empty_state(
        "Choose a location to begin",
        "Search for a city, area or locality — or use "
        "your current location — to see nearby dealerships, "
        "inspection centres and services.",
    )

else:

    map_col, list_col = st.columns(
        [1.5, 1],
        gap="medium",
    )

    # -----------------------------------------------------
    # MAP
    # -----------------------------------------------------

    with map_col:

        z1, z2, z3, _sp = st.columns(
            [1, 1, 1.3, 4]
        )

        with z1:

            with st.container(key="mv-btn-off-zin"):

                if st.button(
                    "＋",
                    key="mv_zin",
                    help="Zoom in",
                    use_container_width=True,
                ):
                    ss["mv_zoom_delta"] += 1

        with z2:

            with st.container(key="mv-btn-off-zout"):

                if st.button(
                    "－",
                    key="mv_zout",
                    help="Zoom out",
                    use_container_width=True,
                ):
                    ss["mv_zoom_delta"] -= 1

        with z3:

            with st.container(key="mv-btn-off-zreset"):

                if st.button(
                    "Reset view",
                    key="mv_zreset",
                    use_container_width=True,
                ):
                    reset_view()
                    st.rerun()

        fig = build_map(
            places,
            loc,
            selected,
        )

        plot_config = {
            "scrollZoom": True,
            "displaylogo": False,
            "modeBarButtonsToRemove": [
                "lasso2d",
                "select2d",
            ],
        }

        event = None

        try:

            event = st.plotly_chart(
                fig,
                key="mv_map_chart",
                on_select="rerun",
                selection_mode="points",
                use_container_width=True,
                config=plot_config,
            )

        except TypeError:

            # Fallback for Streamlit versions without
            # Plotly chart-selection support.
            st.plotly_chart(
                fig,
                use_container_width=True,
                config=plot_config,
            )

            st.caption(
                "Marker selection is unavailable in this "
                "Streamlit version. Use View on Map on a card."
            )

        # -------------------------------------------------
        # APPLY MARKER SELECTION
        # -------------------------------------------------

        try:

            points = (
                event.selection.points
                if event is not None
                else []
            )

            clicked = (
                points[0].get("customdata")
                if points
                else None
            )

            if isinstance(clicked, (list, tuple)):
                clicked = clicked[0] if clicked else None

            if (
                clicked
                and clicked in by_id
                and clicked != ss["mv_last_event"]
            ):

                ss["mv_last_event"] = clicked
                ss["mv_selected"] = clicked

                st.rerun()

        except (
            AttributeError,
            KeyError,
            IndexError,
            TypeError,
        ):
            pass

        st.markdown(
            """
            <div class="mv-note">
                Distances are approximate straight-line distances.
                Map ©
                <a href="https://www.openstreetmap.org/copyright"
                   target="_blank" rel="noopener">
                    OpenStreetMap
                </a>
                contributors.
            </div>
            """,
            unsafe_allow_html=True,
        )

    # -----------------------------------------------------
    # RESULT CARDS
    # -----------------------------------------------------

    with list_col:

        if load_error:

            st.error(
                load_error + " Please try again in a minute."
            )

            if st.button(
                "↻ Retry",
                key="mv_retry",
            ):
                st.rerun()

        else:

            st.markdown(
                f"**{len(places)} place(s) found** "
                f"within {ss['mv_radius']} km"
            )

            if purpose == "check":

                st.markdown(
                    """
                    <div class="mv-note">
                        Dedicated inspection centres are sparsely
                        mapped in OpenStreetMap. Mechanics and
                        diagnostics shops are included as alternatives.
                        Please confirm services with the business
                        before visiting.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            if (
                purpose == "find"
                and "authorized" in active_subs
            ):

                st.markdown(
                    """
                    <div class="mv-note">
                        Brand/operator-listed results are based on
                        OpenStreetMap tags. This does not confirm
                        official manufacturer authorisation.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with st.container(
                height=600,
                border=False,
            ):

                if not places:

                    empty_state(
                        "No places found here",
                        "Nothing matching these filters is mapped "
                        "in OpenStreetMap within this radius. Try a "
                        "larger radius, fewer filters, or a nearby area.",
                    )

                for index, place in enumerate(places):

                    is_selected = (
                        place["id"] == ss["mv_selected"]
                    )

                    meta = []

                    if place["address"]:
                        meta.append(
                            esc(place["address"])
                        )

                    meta.append(
                        f"≈ {fmt_distance(place['distance'])} away"
                    )

                    if place["phone"]:
                        meta.append(
                            f"☎ {esc(place['phone'])}"
                        )

                    if place["hours"]:
                        meta.append(
                            f"🕒 {esc(place['hours'])}"
                        )

                    tags_html = (
                        f'<span class="tag">'
                        f'{esc(place["category"])}'
                        f'</span>'
                    )

                    for extra_category in place["also"]:

                        tags_html += (
                            f'<span class="tag">'
                            f'{esc(extra_category)}'
                            f'</span>'
                        )

                    if place["pre_owned"]:

                        tags_html += (
                            '<span class="tag">Pre-owned</span>'
                        )

                    st.markdown(
                        f"""
                        <div class="mv-card {'sel' if is_selected else ''}">
                            <div class="nm">
                                {esc(place['name'])}
                            </div>
                            {tags_html}
                            <div class="meta">
                                {'<br>'.join(meta)}
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    b1, b2, b3 = st.columns(3)

                    with b1:

                        st.button(
                            "View on Map",
                            key=f"mv_view_{index}",
                            use_container_width=True,
                            on_click=select_place,
                            args=(place["id"],),
                        )

                    with b2:

                        st.link_button(
                            "Directions",
                            directions_url(
                                place["lat"],
                                place["lon"],
                                loc,
                            ),
                            use_container_width=True,
                        )

                    with b3:

                        phone_link = tel_url(
                            place["phone"]
                        )

                        if phone_link:

                            st.link_button(
                                "Contact",
                                phone_link,
                                use_container_width=True,
                            )


    # =====================================================
    # G. SELECTED LOCATION DETAILS
    # =====================================================

    if selected:

        st.write("")

        rows = [
            (
                '<div class="row">'
                f'<b>Category:</b> {esc(selected["category"])}'
                + (
                    f' · {esc(", ".join(selected["also"]))}'
                    if selected["also"]
                    else ""
                )
                + "</div>"
            )
        ]

        if selected["brand"]:

            rows.append(
                f'<div class="row">'
                f'<b>Brand:</b> {esc(selected["brand"])}'
                f'</div>'
            )

        if selected["address"]:

            rows.append(
                f'<div class="row">'
                f'<b>Address:</b> {esc(selected["address"])}'
                f'</div>'
            )

        rows.append(
            f'<div class="row">'
            f'<b>Distance:</b> ≈ '
            f'{fmt_distance(selected["distance"])} '
            f'(straight line)'
            f'</div>'
        )

        if selected["phone"]:

            rows.append(
                f'<div class="row">'
                f'<b>Phone:</b> {esc(selected["phone"])}'
                f'</div>'
            )

        if selected["hours"]:

            rows.append(
                f'<div class="row">'
                f'<b>Opening hours:</b> {esc(selected["hours"])}'
                f'</div>'
            )

        if selected["website"]:

            site = web_url(
                selected["website"]
            )

            rows.append(
                f'<div class="row">'
                f'<b>Website:</b> '
                f'<a href="{esc(site)}" target="_blank" '
                f'rel="noopener">'
                f'{esc(selected["website"])}'
                f'</a></div>'
            )

        st.markdown(
            f"""
            <div class="mv-detail">
                <h3>{esc(selected['name'])}</h3>
                {''.join(rows)}
            </div>
            """,
            unsafe_allow_html=True,
        )

        a1, a2, a3, a4, _sp = st.columns(
            [1.2, 1.2, 1.2, 1.2, 2]
        )

        with a1:

            st.link_button(
                "Get Directions",
                directions_url(
                    selected["lat"],
                    selected["lon"],
                    loc,
                ),
                use_container_width=True,
            )

        with a2:

            phone_link = tel_url(
                selected["phone"]
            )

            if phone_link:

                st.link_button(
                    "Call",
                    phone_link,
                    use_container_width=True,
                )

        with a3:

            osm_type, osm_id = selected["id"].split("/")

            st.link_button(
                "View on OSM",
                (
                    "https://www.openstreetmap.org/"
                    f"{quote(osm_type)}/{quote(osm_id)}"
                ),
                use_container_width=True,
            )

        with a4:

            st.button(
                "Clear selection",
                key="mv_clear_sel",
                use_container_width=True,
                on_click=lambda: ss.update(
                    mv_selected=None,
                    mv_last_event=None,
                ),
            )


# =========================================================
# H. AUTOMOTIVE JOURNEY STRIP
# =========================================================

st.write("")

stages = [
    "Discover a Vehicle",
    "Find a Dealer",
    "Inspect a Car",
    "Purchase",
    "Maintain Your Car",
]

highlight = {
    "find": (0, 1),
    "check": (2,),
    "care": (4,),
}[purpose]

strip = (
    '<span class="mv-arrow">→</span>'
).join(
    (
        f'<span class="mv-step '
        f'{"hl" if index in highlight else ""}">'
        f'{stage}'
        f'</span>'
    )
    for index, stage in enumerate(stages)
)

st.markdown(
    f'<div class="mv-journey">{strip}</div>',
    unsafe_allow_html=True,
)

st.write("")
