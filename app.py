import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st



# ============================================================================
# PAGE CONFIGURATION
# ============================================================================

st.set_page_config(
    page_title="AI-AutoInsight | Discover the True Value of Your Car",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ============================================================================
# PROJECT IMPORTS
# ============================================================================

from database.data_loader import load_dataset, resolve_columns

from database.nebula import (
    render_nav,
    top_nav,
    hero_section,
    feature_cards,
    brand_strip,
    mk_heading,
    panel,
    site_footer,
    page_header,
    _md as md,
    _esc,
    vehicle_card_html,
    why_cards,
    enhance_frontend,
    format_inr,
)

# ============================================================================
# PROJECT PATHS AND SETTINGS
# ============================================================================

BASE_DIR = Path(__file__).resolve().parent

# None = automatic dataset discovery.
USED_CAR_DATASET = None
EV_DATASET = None

EXCLUDED_DIRS = {
    "venv",
    ".venv",
    "env",
    "node_modules",
    "__pycache__",
    "site-packages",
    ".git",
}

EV_PATTERN = re.compile(
    r"(^|[^a-z])evs?([^a-z]|$)|electric|battery"
)

CAR_PATTERN = re.compile(
    r"car|vehicle|used|auto"
)

# ============================================================================
# FEATURE STATUS
# ============================================================================

# live = implemented and tested
# auto = show preview when its dataset exists
# planned = not implemented yet

FEATURE_STATUS = {
    "price": "planned",
    "shap": "planned",
    "recommend": "planned",
    "ev": "auto",
    "maintenance": "planned",
    "insights": "auto",
}

FEATURES = [
    (
        "Used-Car Price Prediction",
        "Predict an estimated vehicle price from relevant car attributes.",
        "price",
    ),
    (
        "SHAP Explainability",
        "Understand which vehicle features influence a price prediction.",
        "shap",
    ),
    (
        "Car Recommendations",
        "Compare vehicles against your preferences and budget.",
        "recommend",
    ),
    (
        "EV Analytics",
        "Explore electric vehicle range, battery capacity and performance.",
        "ev",
    ),
    (
        "Maintenance Risk",
        "Explore vehicle maintenance-risk categories.",
        "maintenance",
    ),
    (
        "Vehicle Insights",
        "Study vehicle prices, fuel types, mileage and dataset patterns.",
        "insights",
    ),
]

STATUS_LABEL = {
    "live": "Live",
    "preview": "Data preview",
    "planned": "Planned",
}

# ============================================================================
# SESSION STATE
# ============================================================================

if "website_section" not in st.session_state:
    st.session_state.website_section = "Home"

if st.session_state.website_section not in ("Home", "About"):
    st.session_state.website_section = "Home"

if "cmp_pick" not in st.session_state:
    st.session_state.cmp_pick = []

# ============================================================================
# SHARED THEME AND NAVIGATION
# ============================================================================

# Inject CSS before rendering the page.
enhance_frontend()
 


# ============================================================================
# DATASET DISCOVERY
# ============================================================================

@st.cache_data(show_spinner=False, ttl=300)
def discover_datasets(base_dir_str, used_override, ev_override):
    """Find used-car and EV CSV files inside the project."""

    base = Path(base_dir_str)
    csv_files = []

    for root, dirs, files in os.walk(base):

        try:
            depth = len(Path(root).relative_to(base).parts)
        except ValueError:
            depth = 99

        dirs[:] = [
            directory
            for directory in dirs
            if directory.lower() not in EXCLUDED_DIRS
            and not directory.startswith(".")
            and not directory.lower().startswith("venv")
            and depth < 3
        ]

        for filename in files:
            if filename.lower().endswith(".csv"):
                csv_files.append(Path(root) / filename)

    def pick(override, matcher):

        if override:
            path = base / override
            return str(path) if path.is_file() else None

        matches = [
            path
            for path in csv_files
            if matcher(path.stem.lower())
        ]

        if not matches:
            return None

        return str(
            max(matches, key=lambda path: path.stat().st_size)
        )

    ev_path = pick(
        ev_override,
        lambda stem: bool(EV_PATTERN.search(stem)),
    )

    used_path = pick(
        used_override,
        lambda stem: (
            bool(CAR_PATTERN.search(stem))
            and not EV_PATTERN.search(stem)
        ),
    )

    return {
        "used": used_path,
        "ev": ev_path,
        "all": sorted(
            str(path.relative_to(base))
            for path in csv_files
        )[:8],
    }

# ============================================================================
# CSV LOADING
# ============================================================================

@st.cache_data(show_spinner=False, ttl=300)
def load_csv(path_str, mtime):

    for encoding in ("utf-8", "utf-8-sig", "latin-1"):

        try:
            return pd.read_csv(
                path_str,
                encoding=encoding,
                low_memory=False,
            )

        except UnicodeDecodeError:
            continue

        except Exception:
            return None

    return None


def get_dataset(path_str):

    if not path_str:
        return None

    try:
        return load_csv(
            path_str,
            os.path.getmtime(path_str),
        )

    except Exception:
        return None

# ============================================================================
# DATA COLUMN HELPERS
# ============================================================================

def _norm(name):

    return re.sub(
        r"[^a-z0-9]+",
        "_",
        str(name).lower(),
    ).strip("_")


def find_col(df, exact, contains=()):

    if df is None:
        return None

    norm = {
        _norm(column): column
        for column in df.columns
    }

    for key in exact:
        if key in norm:
            return norm[key]

    for key in contains:
        for normalized, original in norm.items():

            if key in normalized:
                return original

    return None


def to_num(series):

    if pd.api.types.is_numeric_dtype(series):
        return series

    cleaned = (
        series.astype(str)
        .str.replace(r"[^0-9.\-]", "", regex=True)
    )

    return pd.to_numeric(
        cleaned,
        errors="coerce",
    )


def used_car_columns(df):

    return {
        "price": find_col(
            df,
            [
                "price",
                "selling_price",
                "sellingprice",
                "car_price",
                "resale_price",
                "price_inr",
                "price_usd",
            ],
            ["price"],
        ),

        "fuel": find_col(
            df,
            ["fuel_type", "fuel", "fueltype"],
            ["fuel"],
        ),

        "year": find_col(
            df,
            [
                "year",
                "manufacture_year",
                "model_year",
                "registration_year",
            ],
            ["year"],
        ),

        "km": find_col(
            df,
            [
                "km_driven",
                "kms_driven",
                "odometer",
                "mileage",
                "kilometers",
            ],
            ["km", "odometer", "mileage"],
        ),

        "brand": find_col(
            df,
            [
                "brand",
                "make",
                "manufacturer",
                "company",
            ],
            ["brand", "manufact"],
        ),
    }


def ev_columns(df):

    return {
        "range": find_col(
            df,
            [
                "range",
                "range_km",
                "electric_range",
                "range_km_wltp",
            ],
            ["range"],
        ),

        "battery": find_col(
            df,
            [
                "battery_capacity",
                "battery_capacity_kwh",
                "battery_kwh",
                "battery",
            ],
            ["battery_cap", "battery", "kwh"],
        ),

        "brand": find_col(
            df,
            [
                "brand",
                "make",
                "manufacturer",
                "company",
            ],
            ["brand", "manufact"],
        ),
    }

# ============================================================================
# FEATURE STATUS HELPERS
# ============================================================================

def resolve_status(key, used_ok, ev_ok):

    status = FEATURE_STATUS.get(
        key,
        "planned",
    )

    if status == "auto":

        if key == "insights":
            return "preview" if used_ok else "planned"

        if key == "ev":
            return "preview" if ev_ok else "planned"

        return "planned"

    if status in STATUS_LABEL:
        return status

    return "planned"

# ============================================================================
# PAGE DISCOVERY
# ============================================================================

def first_page(candidates):

    for candidate in candidates:

        page_path = BASE_DIR / candidate

        if page_path.is_file():
            return candidate

    return None


def open_page(candidates, warning_message):

    page = first_page(candidates)

    if page:
        st.switch_page(page)
    else:
        st.warning(warning_message)

# ============================================================================
# POPULAR BRAND COUNTS
# ============================================================================

@st.cache_data(show_spinner=False, ttl=300)
def popular_brand_counts(path_str, mtime):

    df = get_dataset(path_str)

    if df is None:
        return {}

    column = find_col(
        df,
        [
            "make",
            "brand",
            "manufacturer",
            "company",
        ],
        ["make", "brand"],
    )

    if not column:
        return {}

    names = (
        df[column]
        .astype(str)
        .str.lower()
        .str.strip()
    )

    wanted = {
        "Maruti Suzuki": "maruti",
        "Hyundai": "hyundai",
        "Tata": "tata",
        "Mahindra": "mahindra",
        "Toyota": "toyota",
        "Honda": "honda",
        "BMW": "bmw",
        "Mercedes-Benz": "mercedes",
    }

    return {
        label: int(
            names.str.contains(
                key,
                regex=False,
                na=False,
            ).sum()
        )
        for label, key in wanted.items()
    }

# ============================================================================
# LOAD PROJECT DATA
# ============================================================================

found = discover_datasets(
    str(BASE_DIR),
    USED_CAR_DATASET,
    EV_DATASET,
)

used_df = get_dataset(found["used"])
ev_df = get_dataset(found["ev"])

used_ok = (
    used_df is not None
    and not used_df.empty
)

ev_ok = (
    ev_df is not None
    and not ev_df.empty
)

statuses = {
    key: resolve_status(key, used_ok, ev_ok)
    for _, _, key in FEATURES
}

# ============================================================================
# FEATURED CAR RECORDS
# ============================================================================

def featured_records(limit=4):
    """
    Load real vehicle records through the existing project data loader.

    Sort newest model years first, then lowest kilometres.
    Avoid duplicate brands where a brand column is available.
    """

    try:
        data, _path, error = load_dataset("used")

    except Exception as exc:
        return [], None, str(exc)

    if data is None or data.empty:
        return (
            [],
            None,
            error or "Used-car data is not available.",
        )

    try:
        columns = resolve_columns(data, "used")

    except Exception as exc:
        return [], None, str(exc)

    required = [
        columns.get("name"),
        columns.get("year"),
        columns.get("price"),
        columns.get("km"),
    ]

    if not all(required):
        return (
            [],
            columns,
            "The used-car dataset is missing name, year, price or kilometre columns.",
        )

    pool = data.copy()

    pool["_price_numeric"] = to_num(
        pool[columns["price"]]
    )

    pool["_year_numeric"] = to_num(
        pool[columns["year"]]
    )

    pool["_km_numeric"] = to_num(
        pool[columns["km"]]
    )

    pool = pool[
        (pool["_price_numeric"] > 50000)
        & pool["_year_numeric"].notna()
        & (pool["_km_numeric"] >= 1000)
    ]

    if pool.empty:
        return [], columns, "No suitable vehicle records were found."

    pool = pool.sort_values(
        ["_year_numeric", "_km_numeric"],
        ascending=[False, True],
    )

    brand_column = columns.get("brand")

    if brand_column and brand_column in pool.columns:
        pool = pool.drop_duplicates(
            subset=[brand_column],
            keep="first",
        )

    return [
        (index, row, columns)
        for index, row in pool.head(limit).iterrows()
    ], columns, None

# ============================================================================
# SAFE VALUE HELPERS
# ============================================================================

def safe_value(row, column):

    if not column or column not in row.index:
        return None

    value = row[column]

    if value is None or pd.isna(value):
        return None

    value = str(value).strip()

    if value.lower() in (
        "",
        "nan",
        "none",
        "unknown",
        "null",
    ):
        return None

    return value

# ============================================================================
# TOP NAVIGATION
# ============================================================================

current_section = st.session_state.website_section

top_nav(active="Home" if current_section == "Home" else "About")


# ============================================================================
# HOME PAGE
# ============================================================================

if current_section == "Home":

    # ------------------------------------------------------------------------
    # HERO IMAGE
    # ------------------------------------------------------------------------

    hero_section()

    # ------------------------------------------------------------------------
    # ONE FUNCTIONAL FLOATING SEARCH BAR
    # ------------------------------------------------------------------------


    # ------------------------------------------------------------------------
    # PREMIUM FLOATING SEARCH BAR
    # ------------------------------------------------------------------------


    # ------------------------------------------------------------------------
    # CLEAN PREMIUM HOMEPAGE SEARCH
    # ------------------------------------------------------------------------

    st.markdown("""
    <style>
    .st-key-hero-search-wrap {
        max-width: 1050px;
        margin: -38px auto 38px auto;
        position: relative;
        z-index: 10;
    }

    .st-key-hero-search-wrap [data-testid="stForm"] {
        background: #FFFFFF;
        border: 1px solid #E6EAE3;
        border-radius: 14px;
        padding: 10px 12px;
        box-shadow: 0 9px 28px rgba(24, 51, 46, 0.12);
    }

    .st-key-hero-search-wrap input {
        height: 48px !important;
        background: #F7F8F3 !important;
        border: 1px solid #E6EAE3 !important;
        border-radius: 9px !important;
        color: #18332E !important;
        font-size: 14px !important;
        box-shadow: none !important;
    }

    .st-key-hero-search-wrap input:focus {
        border-color: #087A65 !important;
    }

    .st-key-hero-search-wrap [data-testid="stFormSubmitButton"] button {
        height: 48px !important;
        background: #064E43 !important;
        color: white !important;
        border: none !important;
        border-radius: 9px !important;
        font-size: 13px !important;
        font-weight: 700 !important;
        transition: background 0.2s ease;
    }

    .st-key-hero-search-wrap [data-testid="stFormSubmitButton"] button:hover {
        background: #087A65 !important;
    }

    @media(max-width: 700px) {
        .st-key-hero-search-wrap {
            margin: -18px 10px 28px;
        }
    }
    </style>
    """, unsafe_allow_html=True)

    with st.container(key="hero-search-wrap"):
        with st.form("hero_search_form", clear_on_submit=False):

            search_col, button_col = st.columns(
                [5, 1.35],
                vertical_alignment="center",
                gap="small"
            )

            with search_col:
                search_query = st.text_input(
                    "Search cars",
                    placeholder="Search by brand, model or car name...",
                    label_visibility="collapsed",
                    key="hero_search_input"
                )

            with button_col:
                search_clicked = st.form_submit_button(
                    "Search  →",
                    use_container_width=True
                )

    if search_clicked:
        if search_query.strip():
            st.session_state["homepage_car_query"] = search_query.strip()
            st.switch_page("pages/discover_cars.py")
        else:
            st.warning("Please enter a car brand or model.")


    # ------------------------------------------------------------------------
    # FEATURE CARDS
    # ------------------------------------------------------------------------

    mk_heading(
        "Explore AI-AutoInsight",
        "Everything you need to make smarter automotive decisions.",
    )

    feature_cards([
        (
            "price",
            "Price Prediction",
            "Get estimated vehicle prices using AI.",
        ),
        (
            "compare",
            "Car Comparison",
            "Compare vehicles and find the right option.",
        ),
        (
            "insights",
            "AI Insights",
            "Understand vehicle trends and important factors.",
        ),
        (
            "ev",
            "EV Insights",
            "Explore electric vehicles and their specifications.",
        ),
    ])

    # ------------------------------------------------------------------------
    # POPULAR BRANDS
    # ------------------------------------------------------------------------

    mk_heading(
        "Explore Popular Brands",
        "Discover vehicles from popular automotive manufacturers.",
    )

    count_path = (
        BASE_DIR
        / "data"
        / "cleaned"
        / "used_cars_cleaned.csv"
    )

    if count_path.is_file():
        count_path = str(count_path)
    else:
        count_path = found["used"]

    if count_path:
        try:
            counts = popular_brand_counts(
                count_path,
                os.path.getmtime(count_path),
            )
        except Exception:
            counts = {}
    else:
        counts = {}

    brand_labels = [
        "Maruti Suzuki",
        "Hyundai",
        "Tata",
        "Mahindra",
        "Toyota",
        "Honda",
        "BMW",
        "Mercedes-Benz",
    ]

    brand_strip([
        (brand, f"{counts.get(brand, 0):,}")
        for brand in brand_labels
    ])

    # ------------------------------------------------------------------------
    # FEATURED USED CARS
    # ------------------------------------------------------------------------

    mk_heading(
        "Featured Used Cars",
        "Explore real vehicle records from the project's used-car dataset.",
    )

    featured, fcols, ferr = featured_records(limit=4)

    if not featured:

        st.info(
            ferr
            or "No vehicle listings are available right now."
        )

    else:

        vehicle_columns = st.columns(
            len(featured),
            gap="medium",
        )

        for display_col, (idx, row, columns) in zip(
            vehicle_columns,
            featured,
        ):

            name = (
                safe_value(row, columns.get("name"))
                or f"Vehicle {idx}"
            )

            year = safe_value(row, columns.get("year"))
            fuel = safe_value(row, columns.get("fuel"))
            transmission = safe_value(row, columns.get("transmission"))
            city = safe_value(row, columns.get("city"))

            km_value = None
            km_column = columns.get("km")

            if km_column and km_column in row.index:
                km_value = pd.to_numeric(
                    row[km_column],
                    errors="coerce",
                )

            price_value = row[columns["price"]]

            specs = [
                year[:4] if year else None,
                fuel.title() if fuel else None,
                (
                    f"{km_value:,.0f} km"
                    if pd.notna(km_value)
                    else None
                ),
                transmission.title() if transmission else None,
            ]

            with display_col:

                md(
                    vehicle_card_html(
                        name.title(),
                        format_inr(price_value),
                        specs,
                        city or "",
                    )
                )

                view_col, compare_col = st.columns(
                    2,
                    gap="small",
                )

                with view_col:

                    if st.button(
                        "View Details",
                        key=f"feat_view_{idx}",
                        use_container_width=True,
                        type="primary",
                    ):

                        st.session_state[
                            "selected_car_record"
                        ] = int(idx)

                        open_page(
                            [
                                "pages/price_prediction.py",
                                "pages/predict_price.py",
                            ],
                            "The vehicle details page was not found.",
                        )

                with compare_col:

                    picks = st.session_state["cmp_pick"]

                    if idx in picks:

                        st.button(
                            "✓ Added",
                            key=f"feat_cmp_{idx}",
                            use_container_width=True,
                            disabled=True,
                        )

                    elif len(picks) >= 4:

                        st.button(
                            "Limit 4",
                            key=f"feat_cmp_{idx}",
                            use_container_width=True,
                            disabled=True,
                        )

                    else:

                        if st.button(
                            "Compare",
                            key=f"feat_cmp_{idx}",
                            use_container_width=True,
                        ):

                            picks.append(int(idx))
                            st.rerun()

        # Comparison action

        selected_cars = st.session_state.get("cmp_pick", [])

        if selected_cars:

            if len(selected_cars) >= 2:

                if st.button(
                    f"Compare {len(selected_cars)} selected cars →",
                    key="feat_open_cmp",
                    type="primary",
                ):

                    open_page(
                        [
                            "pages/comparison.py",
                            "pages/compare_cars.py",
                        ],
                        "The car comparison page was not found.",
                    )

            else:

                st.caption(
                    "Select one more car to compare vehicles."
                )

    # ------------------------------------------------------------------------
    # WHY AI-AUTOINSIGHT
    # ------------------------------------------------------------------------

    total = len(used_df) if used_ok else None

    mk_heading(
        "Why AI-AutoInsight?",
        "Technology and automotive data working together for smarter decisions.",
    )

    why_cards([
        (
            "price",
            "AI Price Estimates",
            "A trained gradient-boosting model estimates used-car values.",
        ),
        (
            "insights",
            "Understand Vehicle Factors",
            "Explore the factors and trends that influence vehicle prices.",
        ),
        (
            "browse",
            "Real Listing Data",
            (
                f"{total:,} used-car records"
                if total
                else "Used-car records"
            )
            + " support vehicle exploration and analysis.",
        ),
        (
            "ev",
            "EV and Maintenance Insights",
            "Explore electric-vehicle information and maintenance-related tools.",
        ),
    ])

    
# ============================================================================
# ABOUT PAGE
# ============================================================================

else:

    page_header(
        "About AI-AutoInsight",
        "Bringing machine learning and automotive data together.",
    )

    panel(
        "Smarter insights for better car decisions",
        """
        <p>
            AI-AutoInsight is a data science and machine learning project
            that analyses used cars and electric vehicles.
            It combines data preparation, predictive modelling,
            interactive analytics and explainable AI in a single
            web application.
        </p>

        <p>
            The goal is to make model predictions easier to understand,
            rather than showing numbers alone.
        </p>
        """,
    )

    # ------------------------------------------------------------------------
    # FEATURE IMPLEMENTATION STATUS
    # ------------------------------------------------------------------------

    rows = "".join(
        (
            f'<div class="mk-status-row">'
            f'<span>{_esc(title)}</span>'
            f'<span class="mk-status {statuses[key]}">'
            f'{STATUS_LABEL[statuses[key]]}'
            f'</span>'
            f'</div>'
        )
        for title, _, key in FEATURES
    )

    panel(
        "What is implemented today",
        rows,
    )

    # ------------------------------------------------------------------------
    # CONTACT FORM
    # ------------------------------------------------------------------------

    mk_heading(
        "Contact Us",
        "Have a question or feedback about AI-AutoInsight?",
    )

    with st.form(
        "contact_form",
        clear_on_submit=True,
    ):

        name = st.text_input(
            "Your name",
            placeholder="Enter your name",
        )

        email = st.text_input(
            "Your email",
            placeholder="Enter your email address",
        )

        subject = st.selectbox(
            "Topic",
            [
                "General enquiry",
                "Price prediction",
                "EV analytics",
                "Report a problem",
                "Feedback",
            ],
        )

        message = st.text_area(
            "Your message",
            height=150,
            placeholder="Write your message here...",
        )

        submitted = st.form_submit_button(
            "Submit Message",
            type="primary",
            use_container_width=True,
        )

        if submitted:

            if (
                not name.strip()
                or not email.strip()
                or not message.strip()
            ):

                st.error(
                    "Please complete your name, email and message."
                )

            elif (
                "@" not in email
                or "." not in email.split("@")[-1]
            ):

                st.error(
                    "Please enter a valid email address."
                )

            else:

                st.success(
                    "Your form details are valid. "
                    "Email delivery is not configured yet, "
                    "so your message has not been sent."
                )

    if st.button(
        "← Back to Home",
        key="about_back",
    ):

        st.session_state.website_section = "Home"
        st.rerun()

# ============================================================================
# FOOTER
# ============================================================================

# Add space only on the Home page
if current_section == "Home":
    st.markdown(
        """
        <div style="
            height: 40px;
            width: 100%;
        "></div>
        """,
        unsafe_allow_html=True,
    )

site_footer()