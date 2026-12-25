import os
import sys
import html

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pandas as pd
import streamlit as st

from database.data_loader import load_dataset, numeric, resolve_columns
from database.nebula import (
    empty_state,
    footer,
    format_inr,
    inject_theme,
    page_header,
    require_login,
    section,
)

st.set_page_config(
    page_title="Discover Cars | AI-AutoInsight",
    page_icon="🚘",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme()
require_login("Recommendations")


# ============================================================
# NEBULA DRIVE — PREMIUM VISUAL DESIGN
# ============================================================

st.markdown(
    """
    <style>
    .block-container {
        max-width: 1500px;
        padding-top: 1.2rem;
        padding-bottom: 3rem;
    }

    /* Animated hero */
    .nd-hero {
        position: relative;
        overflow: hidden;
        isolation: isolate;
        padding: clamp(24px, 4vw, 46px);
        margin: 10px 0 26px;
        border: 1px solid rgba(83, 225, 210, .25);
        border-radius: 24px;
        background:
            radial-gradient(ellipse at 85% 10%,
                rgba(49, 207, 194, .20), transparent 36%),
            radial-gradient(ellipse at 10% 110%,
                rgba(197, 166, 101, .10), transparent 38%),
            linear-gradient(130deg, #101821, #202d39 60%, #121d27);
        animation: ndFadeIn .75s ease-out both;
    }

    .nd-hero::after {
        content: "";
        position: absolute;
        width: 240px;
        height: 240px;
        right: -90px;
        top: -110px;
        border: 1px solid rgba(100, 232, 216, .20);
        border-radius: 50%;
        box-shadow:
            0 0 0 28px rgba(100, 232, 216, .025),
            0 0 0 58px rgba(100, 232, 216, .02);
        animation: ndOrbit 14s linear infinite;
        z-index: -1;
    }

    .nd-eyebrow {
        color: #73e5d8;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 2.8px;
        text-transform: uppercase;
        margin-bottom: 12px;
    }

    .nd-headline {
        color: #f5f7fa;
        font-size: clamp(29px, 4vw, 46px);
        font-weight: 850;
        letter-spacing: -1.3px;
        line-height: 1.12;
        margin: 0 0 14px;
        max-width: 760px;
    }

    .nd-headline span {
        color: #72e4d5;
    }

    .nd-description {
        color: #c0cbd5;
        font-size: 15px;
        line-height: 1.8;
        max-width: 670px;
        margin: 0;
    }

    .nd-hero-note {
        display: inline-block;
        margin-top: 20px;
        border: 1px solid rgba(112, 229, 215, .24);
        background: rgba(112, 229, 215, .07);
        border-radius: 30px;
        padding: 8px 13px;
        color: #c9f4ed;
        font-size: 12px;
        letter-spacing: .2px;
    }

    /* Native Streamlit cards */
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: rgba(115, 158, 174, .23) !important;
        border-radius: 17px !important;
        transition:
            transform .22s ease,
            border-color .22s ease,
            box-shadow .22s ease;
    }

    [data-testid="stVerticalBlockBorderWrapper"]:hover {
        border-color: rgba(95, 225, 211, .58) !important;
        box-shadow: 0 12px 30px rgba(0, 0, 0, .18);
        transform: translateY(-3px);
    }

    [data-testid="stImage"] img {
        border-radius: 12px;
        transition: transform .3s ease, filter .3s ease;
    }

    [data-testid="stImage"] img:hover {
        filter: brightness(1.06);
        transform: scale(1.012);
    }

    .nd-car-name {
        font-size: 20px;
        line-height: 1.35;
        font-weight: 780;
        letter-spacing: -.3px;
        overflow-wrap: anywhere;
        margin: 4px 0 5px;
    }

    .nd-price {
        color: #66e3d4;
        font-size: 27px;
        font-weight: 850;
        letter-spacing: -.6px;
        margin: 4px 0 8px;
    }

    .nd-label {
        display: inline-block;
        color: #e8d5a7;
        border: 1px solid rgba(220, 192, 126, .35);
        background: rgba(220, 192, 126, .08);
        padding: 4px 9px;
        border-radius: 20px;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 1px;
        margin-bottom: 9px;
    }

    .nd-muted {
        color: #9cabb8;
        font-size: 12px;
        line-height: 1.6;
    }

    .nd-fact {
        padding: 9px 10px;
        border: 1px solid rgba(140, 165, 179, .13);
        background: rgba(255, 255, 255, .025);
        border-radius: 10px;
        font-size: 12px;
        min-height: 38px;
        overflow-wrap: anywhere;
    }

    .nd-section-kicker {
        color: #74e3d6;
        font-size: 10px;
        font-weight: 800;
        letter-spacing: 2px;
        text-transform: uppercase;
    }

    div[data-testid="stButton"] button {
        border-radius: 10px;
        transition: all .2s ease;
        font-weight: 650;
    }

    div[data-testid="stButton"] button:hover {
        border-color: #66e3d4;
        transform: translateY(-1px);
    }

    div[data-testid="stDownloadButton"] button {
        border-radius: 10px;
    }

    div[data-testid="stMetric"] {
        padding: 12px;
        border: 1px solid rgba(135, 163, 179, .16);
        border-radius: 13px;
        background: rgba(255, 255, 255, .025);
    }

    div[data-testid="stExpander"] {
        border-radius: 13px;
        border-color: rgba(135, 163, 179, .20);
    }

    @keyframes ndFadeIn {
        from { opacity: 0; transform: translateY(12px); }
        to   { opacity: 1; transform: translateY(0); }
    }

    @keyframes ndOrbit {
        from { transform: rotate(0deg); }
        to   { transform: rotate(360deg); }
    }

    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            animation-duration: .01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: .01ms !important;
            scroll-behavior: auto !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


page_header(
    "Discover Cars",
    "Explore vehicles, compare your options, and choose with confidence.",
)

st.markdown(
    """
    <div class="nd-hero">
        <div class="nd-eyebrow">NEBULA DRIVE &nbsp; / &nbsp; DISCOVER</div>
        <div class="nd-headline">
            Your next car.<br>
            <span>Your kind of drive.</span>
        </div>
        <p class="nd-description">
            Find options within your budget, explore vehicle details,
            save your favourites, and compare cars before making a decision.
        </p>
        <div class="nd-hero-note">
            ✦ &nbsp; Smarter discovery. Clearer decisions.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ============================================================
# LOAD VEHICLE CATALOGUE
# ============================================================

raw, _, _ = load_dataset("used")

if raw is None or raw.empty:
    empty_state(
        "Cars are temporarily unavailable",
        "We couldn't load the vehicle catalogue. Please try again later.",
    )
    footer()
    st.stop()

cols = resolve_columns(raw, "used")

price_col = cols.get("price")

if not price_col or price_col not in raw.columns:
    empty_state(
        "Vehicle prices are unavailable",
        "We can't display recommendations right now.",
    )
    footer()
    st.stop()

df = raw.copy().reset_index(drop=True)
df["_rec_id"] = df.index.astype(str)


def valid_col(key):
    col = cols.get(key)
    return col if col and col in df.columns else None


for key in ("price", "km", "year"):
    col = valid_col(key)
    if col:
        df[col] = numeric(df, col)

df = df[df[price_col].notna() & (df[price_col] > 0)].copy()

if df.empty:
    empty_state(
        "No priced vehicles found",
        "There are no vehicles with usable prices to show.",
    )
    footer()
    st.stop()


def safe_text(value, fallback="Not available"):
    if value is None:
        return fallback

    try:
        if pd.isna(value):
            return fallback
    except (TypeError, ValueError):
        pass

    value = str(value).strip()
    return value if value else fallback


def title_for(row):
    name_col = valid_col("name")
    brand_col = valid_col("brand")

    if name_col:
        value = safe_text(row[name_col], "")
        if value:
            return value

    if brand_col:
        value = safe_text(row[brand_col], "")
        if value:
            return value

    return "Used car"


def make_record(row):
    record = {
        "record_id": str(row["_rec_id"]),
        "name": title_for(row),
        "price": float(row[price_col]),
    }

    for key in (
        "brand", "year", "km", "fuel", "transmission",
        "body", "city", "owners", "rating",
    ):
        col = valid_col(key)
        if col and pd.notna(row[col]):
            value = row[col]

            if key in ("year", "km"):
                try:
                    value = int(value)
                except (ValueError, TypeError, OverflowError):
                    value = str(value)
            else:
                value = str(value)

            record[key] = value

    return record


def display_facts(row):
    facts = []

    for key, label in (
        ("year", "Year"),
        ("fuel", "Fuel"),
        ("transmission", "Transmission"),
        ("km", "Driven"),
        ("city", "City"),
        ("owners", "Owners"),
    ):
        col = valid_col(key)

        if not col or pd.isna(row[col]):
            continue

        value = row[col]

        if key == "year":
            try:
                value = str(int(value))
            except (ValueError, TypeError, OverflowError):
                value = safe_text(value)
        elif key == "km":
            try:
                value = f"{int(value):,} km"
            except (ValueError, TypeError, OverflowError):
                value = safe_text(value)
        elif key == "owners":
            value = safe_text(value)
        else:
            value = safe_text(value)

        facts.append((label, value))

    return facts


# ============================================================
# CAR IMAGES
# Prefer a genuine dataset image when one is available.
# Fallbacks are illustrative only, never represented as exact
# photos of the listed vehicle.
# ============================================================

image_col = next(
    (
        candidate
        for candidate in (
            "image_url", "image", "photo_url", "photo", "car_image",
            "image_link", "image_path", "picture_url", "car_photo",
        )
        if candidate in df.columns
    ),
    None,
)

PHOTO_SEDAN = (
    "https://images.unsplash.com/photo-1766918026801-e1b4f8e1ef9d"
    "?auto=format&fit=crop&fm=jpg&q=75&w=900"
)
PHOTO_SUV = (
    "https://images.unsplash.com/photo-1741852199819-0d6dced87317"
    "?auto=format&fit=crop&fm=jpg&q=75&w=900"
)
PHOTO_DEFAULT = (
    "https://images.unsplash.com/photo-1708153672089-35e6055a956e"
    "?auto=format&fit=crop&fm=jpg&q=75&w=900"
)


def get_car_image(row):
    if image_col:
        value = safe_text(row[image_col], "")

        if value.startswith(("https://", "http://")):
            return value, False

        if value:
            candidates = [
                value,
                os.path.join(
                    os.path.abspath(os.path.join(os.path.dirname(__file__), "..")),
                    value,
                ),
            ]

            for candidate in candidates:
                if os.path.isfile(candidate):
                    return candidate, False

    body_col = valid_col("body")
    body = safe_text(row[body_col], "").lower() if body_col else ""

    if any(word in body for word in ("suv", "sport utility", "crossover")):
        return PHOTO_SUV, True

    if any(word in body for word in ("sedan", "saloon")):
        return PHOTO_SEDAN, True

    return PHOTO_DEFAULT, True


# ============================================================
# SHARED SESSION STATE
# ============================================================

if "rec_favourites" not in st.session_state:
    st.session_state["rec_favourites"] = set()

if "rec_compare" not in st.session_state:
    st.session_state["rec_compare"] = set()

st.session_state["rec_favourites"] = set(
    st.session_state["rec_favourites"]
)
st.session_state["rec_compare"] = set(
    st.session_state["rec_compare"]
)


def toggle_favourite(record_id):
    key = f"rec_fav_{record_id}"
    selected = set(st.session_state["rec_favourites"])

    if st.session_state.get(key, False):
        selected.add(record_id)
    else:
        selected.discard(record_id)

    st.session_state["rec_favourites"] = selected


def toggle_compare(record_id):
    key = f"rec_cmp_{record_id}"
    selected = set(st.session_state["rec_compare"])

    if st.session_state.get(key, False):
        if record_id not in selected and len(selected) >= 4:
            st.session_state[key] = False
            st.session_state["rec_compare_message"] = (
                "You can compare up to four cars at a time."
            )
            return

        selected.add(record_id)
    else:
        selected.discard(record_id)

    st.session_state["rec_compare"] = selected
    st.session_state.pop("rec_compare_message", None)


# ============================================================
# SEARCH AND BUDGET
# ============================================================

section(
    "Find your car",
    "Start with your budget, then narrow down the options.",
)

price_min = max(0, int(df[price_col].min()))
price_max = max(price_min, int(df[price_col].max()))

if price_min == price_max:
    price_min = max(0, price_min - 1)
    price_max += 1

q25 = int(df[price_col].quantile(0.25))
q50 = int(df[price_col].quantile(0.50))
q75 = int(df[price_col].quantile(0.75))

default_budget = (
    max(price_min, min(price_max, q25)),
    max(price_min, min(price_max, q75)),
)

if default_budget[0] > default_budget[1]:
    default_budget = (price_min, price_max)

if "rec_budget" not in st.session_state:
    st.session_state["rec_budget"] = default_budget

search_col, preset_col = st.columns([2, 1])

with search_col:
    search_text = st.text_input(
        "Search by car name or brand",
        placeholder="Try Maruti, Hyundai, Honda...",
        key="rec_search_text",
    )

with preset_col:
    st.markdown("**Quick budget**")
    preset = st.selectbox(
        "Choose a budget",
        ["Custom", "Affordable", "Balanced", "Premium", "Any budget"],
        label_visibility="collapsed",
        key="rec_budget_preset",
    )

if preset == "Affordable":
    st.session_state["rec_budget"] = (
        price_min,
        max(price_min, min(price_max, q25)),
    )
elif preset == "Balanced":
    st.session_state["rec_budget"] = (
        max(price_min, min(price_max, q25)),
        max(price_min, min(price_max, q75)),
    )
elif preset == "Premium":
    st.session_state["rec_budget"] = (
        max(price_min, min(price_max, q50)),
        price_max,
    )
elif preset == "Any budget":
    st.session_state["rec_budget"] = (price_min, price_max)

budget = st.slider(
    "Your budget range (₹)",
    min_value=price_min,
    max_value=price_max,
    key="rec_budget",
    format="₹%d",
)

filter_mask = pd.Series(True, index=df.index)

if search_text.strip():
    search_cols = [
        valid_col(key) for key in ("name", "brand", "fuel", "body", "city")
    ]
    search_cols = [col for col in search_cols if col]

    if search_cols:
        search_mask = pd.Series(False, index=df.index)

        for col in search_cols:
            search_mask |= df[col].astype(str).str.contains(
                search_text.strip(),
                case=False,
                na=False,
                regex=False,
            )

        filter_mask &= search_mask

filter_mask &= df[price_col].between(budget[0], budget[1])


# ============================================================
# OPTIONAL FILTERS
# ============================================================

with st.expander("More filters", expanded=False):
    filter_left, filter_right = st.columns(2)

    with filter_left:
        for key, label in (
            ("brand", "Brand"),
            ("fuel", "Fuel type"),
            ("transmission", "Transmission"),
        ):
            col = valid_col(key)

            if not col:
                continue

            options = sorted(df[col].dropna().astype(str).unique())

            chosen = st.multiselect(
                label,
                options,
                key=f"rec_filter_{key}",
                placeholder=f"Any {label.lower()}",
            )

            if chosen:
                filter_mask &= df[col].astype(str).isin(chosen)

    with filter_right:
        year_col = valid_col("year")
        km_col = valid_col("km")
        city_col = valid_col("city")

        if year_col and df[year_col].notna().any():
            y_min = int(df[year_col].min())
            y_max = int(df[year_col].max())

            if y_min < y_max:
                years = st.slider(
                    "Manufacturing year",
                    min_value=y_min,
                    max_value=y_max,
                    value=(y_min, y_max),
                    key="rec_filter_year",
                )
                filter_mask &= df[year_col].between(*years)

        if km_col and df[km_col].notna().any():
            max_km = max(1, int(df[km_col].max()))
            default_km = min(
                max_km,
                max(0, int(df[km_col].quantile(0.90))),
            )

            km_cap = st.number_input(
                "Maximum kilometres driven",
                min_value=0,
                max_value=max_km,
                value=default_km,
                step=5000,
                key="rec_filter_km",
            )

            filter_mask &= df[km_col].notna() & (df[km_col] <= km_cap)

        if city_col:
            cities = sorted(df[city_col].dropna().astype(str).unique())

            selected_cities = st.multiselect(
                "City",
                cities,
                key="rec_filter_city",
                placeholder="Any city",
            )

            if selected_cities:
                filter_mask &= df[city_col].astype(str).isin(selected_cities)


# ============================================================
# RESULTS AND SORTING
# ============================================================

results = df[filter_mask].copy()

sort_choice = st.selectbox(
    "Sort cars by",
    [
        "Recommended for you",
        "Lowest price",
        "Highest price",
        "Newest first",
        "Lowest kilometres driven",
    ],
    key="rec_sort",
)

if not results.empty:
    year_col = valid_col("year")
    km_col = valid_col("km")

    # A transparent ranking heuristic, not a trained ML probability.
    midpoint = (budget[0] + budget[1]) / 2
    width = max(1, budget[1] - budget[0])

    results["_rank_score"] = (
        100
        - (
            (results[price_col] - midpoint).abs() / width
        ).clip(0, 1) * 25
    )

    if year_col and results[year_col].notna().any():
        low, high = results[year_col].min(), results[year_col].max()

        if high > low:
            results["_rank_score"] += (
                (results[year_col] - low) / (high - low)
            ).fillna(0) * 10

    if km_col and results[km_col].notna().any():
        low, high = results[km_col].min(), results[km_col].max()

        if high > low:
            results["_rank_score"] += (
                1 - (results[km_col] - low) / (high - low)
            ).fillna(0) * 10

    if sort_choice == "Lowest price":
        results = results.sort_values(price_col, ascending=True)
    elif sort_choice == "Highest price":
        results = results.sort_values(price_col, ascending=False)
    elif sort_choice == "Newest first" and year_col:
        results = results.sort_values(
            year_col, ascending=False, na_position="last"
        )
    elif sort_choice == "Lowest kilometres driven" and km_col:
        results = results.sort_values(
            km_col, ascending=True, na_position="last"
        )
    else:
        results = results.sort_values(
            ["_rank_score", price_col],
            ascending=[False, True],
        )


# ============================================================
# RESULTS HEADER
# ============================================================

st.divider()

header_left, header_right = st.columns([3, 1])

with header_left:
    section(
        "Cars picked for you",
        "Compare the details and shortlist the cars worth exploring.",
    )

with header_right:
    st.metric("Matching cars", f"{len(results):,}")

if results.empty:
    st.warning(
        "No cars match these choices. Try increasing your budget "
        "or removing one of the filters."
    )
else:
    show_count = st.selectbox(
        "Number of cars to display",
        [6, 9, 12, 18, 30],
        index=1,
        key="rec_show_count",
    )

    visible_results = results.head(show_count)

    for start in range(0, len(visible_results), 3):
        batch = visible_results.iloc[start:start + 3]
        card_columns = st.columns(3)

        for position, (_, row) in enumerate(batch.iterrows()):
            record_id = str(row["_rec_id"])
            car_name = title_for(row)
            facts = display_facts(row)
            photo, illustrative = get_car_image(row)

            with card_columns[position]:
                with st.container(border=True):
                    try:
                        st.image(photo, use_container_width=True)
                    except Exception:
                        st.markdown("🚘 **Vehicle photo unavailable**")
                    
                    is_first = start == 0 and position == 0

                    if is_first and sort_choice == "Recommended for you":
                        st.markdown(
                            '<span class="nd-label">✦ TOP PICK</span>',
                            unsafe_allow_html=True,
                        )
                    elif is_first and sort_choice == "Lowest price":
                        st.markdown(
                            '<span class="nd-label">LOWEST PRICE</span>',
                            unsafe_allow_html=True,
                        )

                    # Native Streamlit text: no HTML car-detail block.
                    st.markdown(
                        f'<div class="nd-car-name">{html.escape(car_name)}</div>',
                        unsafe_allow_html=True,
                    )

                    st.markdown(
                        f'<div class="nd-price">{html.escape(str(format_inr(row[price_col])))}</div>',
                        unsafe_allow_html=True,
                    )

                    if facts:
                        fact_columns = st.columns(2)

                        for i, (label, value) in enumerate(facts):
                            with fact_columns[i % 2]:
                                st.markdown(
                                    f"""
                                    <div class="nd-fact">
                                        <span class="nd-muted">{html.escape(label)}</span><br>
                                        <b>{html.escape(str(value))}</b>
                                    </div>
                                    """,
                                    unsafe_allow_html=True,
                                )
                    else:
                        st.caption("Vehicle details are limited for this listing.")

                    if illustrative:
                        st.caption(
                            "Illustrative photo — exact vehicle image not verified."
                        )

                    st.markdown("---")

                    fav_key = f"rec_fav_{record_id}"
                    cmp_key = f"rec_cmp_{record_id}"

                    if fav_key not in st.session_state:
                        st.session_state[fav_key] = (
                            record_id in st.session_state["rec_favourites"]
                        )

                    if cmp_key not in st.session_state:
                        st.session_state[cmp_key] = (
                            record_id in st.session_state["rec_compare"]
                        )

                    st.checkbox(
                        "♡ Save to shortlist",
                        key=fav_key,
                        on_change=toggle_favourite,
                        args=(record_id,),
                    )

                    st.checkbox(
                        "Select to compare",
                        key=cmp_key,
                        on_change=toggle_compare,
                        args=(record_id,),
                    )

                    if st.button(
                        "Use for valuation →",
                        key=f"rec_select_{record_id}",
                        use_container_width=True,
                        type="primary",
                    ):
                        record = make_record(row)

                        st.session_state["ai_autoinsight_selected_car"] = record
                        st.session_state["selected_car_for_prediction"] = record
                        st.session_state["selected_car_for_maintenance"] = record

                        st.success(f"{car_name} selected.")
                        st.info(
                            "Your selected car is saved for connected pages "
                            "that support shared vehicle selection."
                        )


# ============================================================
# SHORTLIST
# ============================================================

st.divider()
section(
    "♡ My shortlist",
    "Your saved cars stay available during this app session.",
)

favourites = st.session_state["rec_favourites"]
shortlist = df[df["_rec_id"].isin(favourites)].copy()

if shortlist.empty:
    st.info("Your shortlist is empty. Save a car above to add it here.")
else:
    shortlist_data = {
        "Car": shortlist.apply(title_for, axis=1),
        "Price": shortlist[price_col],
    }

    for key, label in (
        ("year", "Year"),
        ("km", "Kilometres"),
        ("fuel", "Fuel"),
        ("transmission", "Transmission"),
        ("city", "City"),
    ):
        col = valid_col(key)
        if col:
            shortlist_data[label] = shortlist[col]

    shortlist_table = pd.DataFrame(shortlist_data, index=shortlist.index)

    st.dataframe(
        shortlist_table,
        use_container_width=True,
        hide_index=True,
    )

    st.download_button(
        "Download shortlist",
        data=shortlist_table.to_csv(index=False).encode("utf-8"),
        file_name="ai_autoinsight_shortlist.csv",
        mime="text/csv",
    )

    if st.button("Clear shortlist"):
        st.session_state["rec_favourites"] = set()

        for record_id in df["_rec_id"]:
            st.session_state[f"rec_fav_{record_id}"] = False

        st.rerun()


# ============================================================
# SIDE-BY-SIDE COMPARISON
# ============================================================

st.divider()
section(
    "⚖️ Compare selected cars",
    "Select up to four cars above to compare their recorded details.",
)

if "rec_compare_message" in st.session_state:
    st.warning(st.session_state["rec_compare_message"])

selected_ids = st.session_state["rec_compare"]
comparison_cars = df[df["_rec_id"].isin(selected_ids)].copy()

if comparison_cars.empty:
    st.info("Choose cars using 'Select to compare' to begin.")
else:
    comparison_rows = []

    for _, row in comparison_cars.iterrows():
        item = {
            "Car": title_for(row),
            "Price": format_inr(row[price_col]),
        }

        for key, label in (
            ("year", "Year"),
            ("km", "Kilometres"),
            ("fuel", "Fuel"),
            ("transmission", "Transmission"),
            ("body", "Body type"),
            ("city", "City"),
            ("owners", "Owners"),
        ):
            col = valid_col(key)
            if col:
                item[label] = safe_text(row[col])

        comparison_rows.append(item)

    st.dataframe(
        pd.DataFrame(comparison_rows).set_index("Car").T,
        use_container_width=True,
    )

    shared_records = [
        make_record(row) for _, row in comparison_cars.iterrows()
    ]

    st.session_state["ai_autoinsight_compare_cars"] = shared_records
    st.session_state["selected_cars_for_comparison"] = shared_records

    if st.button("Clear comparison"):
        st.session_state["rec_compare"] = set()

        for record_id in df["_rec_id"]:
            st.session_state[f"rec_cmp_{record_id}"] = False

        st.session_state.pop("rec_compare_message", None)
        st.rerun()


# ============================================================
# BUYING GUIDANCE AND MARKET SNAPSHOT
# ============================================================

st.divider()

left, right = st.columns(2)

with left:
    section("💡 Before you buy")

    with st.container(border=True):
        st.markdown(
            """
            **A few checks can prevent expensive surprises.**

            - Check service history and ownership documents.
            - Take a test drive before deciding.
            - Arrange an independent mechanical inspection.
            - Compare similar cars instead of choosing on price alone.
            - Confirm insurance, registration and outstanding loans.
            """
        )

with right:
    section("📊 Your market snapshot")

    with st.container(border=True):
        if not results.empty:
            metric_left, metric_right = st.columns(2)

            with metric_left:
                st.metric(
                    "Lowest listed price",
                    format_inr(results[price_col].min()),
                )

            with metric_right:
                st.metric(
                    "Median listed price",
                    format_inr(results[price_col].median()),
                )

            st.caption(
                "Based on available catalogue records; these are not "
                "verified live market offers."
            )
        else:
            st.caption("Apply filters to see the price snapshot.")

if not results.empty:
    export_data = results.drop(
        columns=["_rec_id", "_rank_score"],
        errors="ignore",
    )

    st.download_button(
        "↓ Download matching cars",
        data=export_data.to_csv(index=False).encode("utf-8"),
        file_name="ai_autoinsight_recommended_cars.csv",
        mime="text/csv",
        use_container_width=True,
    )

st.caption(
    "Vehicle details and prices come from available records. "
    "Illustrative photos may not show the exact listed vehicle. "
    "Verify the car's condition, documents and price before buying."
)

footer()
