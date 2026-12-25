
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import shap

PROJECT_DIR = Path(__file__).resolve().parent
MODEL_DIR = PROJECT_DIR / "models"

MODEL_PATH = MODEL_DIR / "gradient_boosting_price_model.pkl"
FEATURES_PATH = MODEL_DIR / "price_model_features.pkl"


# Load the trained price prediction model and feature list
price_model = joblib.load(MODEL_PATH)
price_features = joblib.load(FEATURES_PATH)

# Create the SHAP explainer
shap_explainer = shap.TreeExplainer(price_model)



def explain_car_price(car_features: pd.DataFrame) -> dict:
    if not isinstance(car_features, pd.DataFrame):
        raise TypeError("car_features must be a pandas DataFrame.")

    missing = [
        feature for feature in price_features
        if feature not in car_features.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required features: {missing}"
        )

    # Keep the exact feature order used during model training.
    car_features = car_features[price_features].copy()

    # Predict the price.
    prediction = float(price_model.predict(car_features)[0])

    # Generate SHAP explanation.
    explanation = shap_explainer(car_features)

    # Safely convert the expected value to a Python float.
    baseline_array = np.asarray(
        shap_explainer.expected_value
    ).reshape(-1)

    if baseline_array.size == 0:
        raise ValueError("SHAP returned an empty baseline value.")

    baseline = float(baseline_array[0])

    return {
    "prediction": prediction,
    "baseline": baseline,
    "explanation": explanation,
    "features": car_features,
}