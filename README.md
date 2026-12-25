# AI-AutoInsight 🚗
### Smarter Car Buying with AI

**An AI-Powered Used Car Valuation & Recommendation Platform**

AI-AutoInsight is a web-based application developed to make the used-car buying process easier and more informed. The project uses machine learning and data analytics to help users explore used cars, estimate vehicle prices, compare different options and understand important vehicle-related insights.

I built this project as part of my MCA journey to apply Python programming, machine learning, data analysis and database management to a practical, real-world problem.

## About the Project

Buying a used car involves several decisions, especially when it comes to understanding its market value, comparing vehicles and estimating future maintenance expenses.

AI-AutoInsight brings these activities together in one platform. It combines a Streamlit-based interface with machine learning models and MongoDB Atlas to provide an interactive automotive experience.

## Features

- **Used Car Price Prediction:** Predict the estimated market price of a used car using a trained Gradient Boosting model.
- **Explore Cars:** Browse and discover used cars through the application.
- **Car Comparison:** Compare multiple vehicles and evaluate their specifications and prices.
- **Car Recommendations:** Explore vehicle recommendations.
- **Maintenance Risk Prediction:** Analyze potential vehicle maintenance risk using a trained machine learning model.
- **EV & Fuel Insights:** Explore electric vehicle and fuel-related information using data and ML models.
- **AI Car Advisor:** Get assistance with automotive-related queries.
- **Interactive Data Insights:** View automotive information through charts and visualizations.
- **User Authentication:** Register and log in through a secure authentication system.
- **MongoDB Atlas Integration:** Store and manage user account information using a cloud database.

## Technologies Used

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Web Application | Streamlit |
| Data Processing | Pandas, NumPy |
| Machine Learning | Scikit-learn, XGBoost, CatBoost |
| Data Visualization | Plotly, Matplotlib, Seaborn |
| Model Explainability | SHAP |
| Database | MongoDB Atlas |
| Authentication | Bcrypt |
| Model Management | Joblib, Pickle |
| Development Tools | VS Code, Jupyter Notebook, Git, GitHub |

## Machine Learning Implementation

The project includes multiple trained machine learning models for different automotive applications.

| Application | Model |
|---|---|
| Used Car Price Prediction | Gradient Boosting Regressor |
| Maintenance Risk Prediction | Trained ML Model |
| EV Energy Analysis | Random Forest |
| Fuel Type Prediction | Gradient Boosting |
| Resale Value Estimation | Trained ML Model |

### Price Prediction Model Performance

The used-car price prediction model achieved the following evaluation results during testing:

| Evaluation Metric | Result |
|---|---:|
| R² Score | 0.90576 |
| Mean Absolute Error (MAE) | ₹51,438.83 |
| Root Mean Squared Error (RMSE) | ₹83,739.48 |
| Average Percentage Error | 12.74% |

These metrics represent the model's performance on the evaluation dataset. Actual prediction errors may vary depending on the vehicle and its condition.

## Project Structure

```text
AI-AutoInsight/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── shap_explainer.py
├── hero_suv.jpg
│
├── assets/
│   └── logo/
│
├── database/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── cleaned/
│
├── models/
│   ├── gradient_boosting_price_model.pkl
│   ├── maintenance_risk_model.pkl
│   ├── resale_value_model.pkl
│   ├── ev_energy_random_forest_model.pkl
│   ├── fuel_type_gradient_boosting_model.pkl
│   └── preprocessing and feature files
│
└── pages/
    ├── login.py
    ├── register.py
    ├── discover_cars.py
    ├── price_prediction.py
    ├── comparison.py
    └── other application pages
```

## Getting Started

Follow these steps to run the project on your local machine.

### 1. Clone the repository

```bash
git clone https://github.com/Jyoti0801/AI-AutoInsight.git
```

### 2. Navigate to the project folder

```bash
cd AI-AutoInsight
```

### 3. Create a virtual environment

```bash
python -m venv venv
```

### 4. Activate the environment

For Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Install the required packages

```bash
pip install -r requirements.txt
```

### 6. Configure MongoDB Atlas

Create a `.env` file in the root directory and add your MongoDB Atlas connection string:

```env
MONGO_URI=your_mongodb_atlas_connection_string
```

Use your own database credentials. Never upload `.env` or expose your MongoDB connection string on GitHub.

### 7. Run the application

```bash
python -m streamlit run app.py --server.port 8502
```

Open the application in your browser:

```text
http://localhost:8502
```

## Security

- Passwords are hashed using Bcrypt.
- MongoDB Atlas is used for cloud database connectivity.
- Environment variables are used to configure sensitive credentials.
- Private configuration files are excluded from version control.

## What I Learned

Working on AI-AutoInsight helped me gain practical experience in:

- Working with real-world datasets and data preprocessing.
- Building and evaluating machine learning models.
- Developing interactive applications using Streamlit.
- Integrating Python applications with MongoDB Atlas.
- Implementing user registration and authentication.
- Organizing a multi-page Python application.
- Understanding how machine learning can be applied to real-world problems.

## Future Improvements

- Further improve the accuracy of vehicle price predictions.
- Enhance personalized car recommendations.
- Expand automotive market analysis.
- Continue improving the application experience and usability.

## Developer

**Jyoti Kumari Tomar**

Master of Computer Applications (MCA)

**Project:** AI-AutoInsight – AI-Powered Used Car Valuation & Recommendation Platform

---

*Built with Python, machine learning and a passion for solving practical problems through technology.*