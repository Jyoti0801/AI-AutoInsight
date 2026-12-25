"""
Shared, cached dataset loading for AI-AutoInsight pages.

Rules followed here:
  * No random or fake data is ever generated.
  * A missing file or column returns a specific message, not a vague warning.
  * Column names are matched with the same candidate lists your dashboard.py uses.
"""

from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent

SEARCH_DIRS = [
    ROOT / "data" / "cleaned",
    ROOT / "data" / "processed",
    ROOT / "data",
    ROOT / "outputs",
    ROOT,
]

FILE_CANDIDATES = {
    "used": ["used_cars_cleaned.csv", "used_cars.csv"],
    "ev": ["india_ev_cleaned.csv", "ev_cleaned.csv", "india_ev.csv"],
    "risk": [
        "used_cars_maintenance_risk.csv",
        "maintenance_risk.csv",
        "car_maintenance_risk.csv",
    ],
}

COLUMN_CANDIDATES = {
    "used": {
        "price": ["sale_price", "selling_price", "price", "price_inr"],
        "km": ["kms_run", "km_driven", "kilometers_driven", "mileage_km"],
        "year": ["yr_mfr", "year", "manufacturing_year", "model_year"],
        "brand": ["make", "brand", "car_brand", "manufacturer"],
        "name": ["car_name", "name", "model", "car_model"],
        "fuel": ["fuel_type", "fuel"],
        "transmission": ["transmission", "transmission_type", "gearbox"],
        "owners": ["total_owners", "owner", "owner_type", "owners"],
        "body": ["body_type"],
        "city": ["city", "registered_city", "dealer_city"],
        "risk": ["maintenance_risk", "risk_category", "risk_level"],
    },
    "ev": {
        "price": ["price_lakh_INR", "price_lakh", "price", "sale_price"],
        "battery": [
            "battery_capacity_kWh_new", "battery_capacity_kWh",
            "battery_capacity", "battery_kwh",
        ],
        "motor": ["motor_power_kW", "motor_power", "power_kw"],
        "range": [
            "real_world_range_km", "ARAI_range_km", "arai_range_km",
            "driving_range_km", "range_km",
        ],
        "energy": [
            "energy_consumption_kWh_per_km", "energy_consumption",
            "consumption_kwh_per_km",
        ],
        "brand": ["brand", "make", "manufacturer", "company"],
        "name": ["model", "car_name", "name", "variant"],
    },
}


def _key(value) -> str:
    return (
        str(value).strip().lower().replace(" ", "_").replace("-", "_").replace("/", "_")
    )


def find_col(df: pd.DataFrame, candidates):
    """Return the real column name matching any candidate (case/space tolerant)."""
    if df is None:
        return None
    lookup = {_key(c): c for c in df.columns}
    for candidate in candidates:
        if _key(candidate) in lookup:
            return lookup[_key(candidate)]
    return None


def resolve_columns(df: pd.DataFrame, kind: str) -> dict:
    """Map logical names (price, fuel, ...) to real column names or None."""
    return {
        logical: find_col(df, names)
        for logical, names in COLUMN_CANDIDATES[kind].items()
    }


def numeric(df: pd.DataFrame, column) -> pd.Series:
    if column is None:
        return pd.Series(dtype=float)
    return pd.to_numeric(df[column], errors="coerce")


@st.cache_data(show_spinner=False)
def _read_csv(path_str: str, modified_time: float) -> pd.DataFrame:
    df = pd.read_csv(path_str, low_memory=False)
    df.columns = [str(c).strip() for c in df.columns]
    return df


def locate(kind: str):
    """Return the first existing file path for a dataset kind, else None."""
    for folder in SEARCH_DIRS:
        for filename in FILE_CANDIDATES[kind]:
            path = folder / filename
            if path.is_file():
                return path
    return None


def load_dataset(kind: str):
    """
    Returns (dataframe, path, error_message).
    Exactly one of dataframe / error_message is None.
    """
    path = locate(kind)
    if path is None:
        searched = ", ".join(FILE_CANDIDATES[kind])
        return None, None, (
            f"No {kind} dataset found. Looked for [{searched}] in data/cleaned, "
            f"data/processed, data, outputs and the project root."
        )
    try:
        df = _read_csv(str(path), path.stat().st_mtime)
    except Exception as exc:  # show the real reason
        return None, path, f"Could not read {path.name}: {type(exc).__name__}: {exc}"
    if df.empty:
        return None, path, f"{path.name} was read but contains no rows."
    return df, path, None


def model_status() -> list:
    """Check the trained-model artifacts the price page depends on."""
    model_dir = ROOT / "models"
    items = []
    for filename in ("gradient_boosting_price_model.pkl", "price_model_features.pkl"):
        path = model_dir / filename
        items.append((filename, path.is_file()))
    return items