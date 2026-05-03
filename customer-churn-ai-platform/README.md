# Customer Churn Intelligence Studio

Research-grade and production-ready AI platform for customer churn prediction using the IBM Telco dataset and an explainable XGBoost pipeline.

## What Makes This Project Industry-Level

- **Tuned XGBoost + SMOTE pipeline** for robust churn classification under class imbalance.
- **Multi-model benchmark suite** (XGBoost, Random Forest, HistGradientBoosting, Logistic Regression).
- **Hybrid encoding strategy** (label encoding for binary fields + one-hot for multi-class categorical fields).
- **Correlation-aware feature selection** to keep signal-rich variables and reduce noise.
- **Probability calibration + threshold optimization** for decision-quality production predictions.
- **SHAP-style explainability** for local customer-level reasons and global model-level importance.
- **Business-first outputs**: risk tiers, retention recommendations, and bulk scoring APIs.
- **End-to-end product**: model training, REST backend, interactive frontend dashboard, Docker setup.

## Dataset

- Source: [IBM Telco Customer Churn Dataset (Kaggle)](https://www.kaggle.com/datasets/yeanzc/telco-customer-churn-ibm-dataset)
- Put the CSV as:
  - `data/Telco-Customer-Churn.csv`

## Project Structure

```text
customer-churn-ai-platform/
├── app.py
├── backend/
│   ├── main.py
│   ├── artifacts/
│   └── services/inference.py
├── data/
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── models/
├── notebooks/
├── reports/
│   └── plots/
├── scripts/
│   └── train.py
├── utils/
│   ├── config.py
│   ├── preprocessing.py
│   ├── retention.py
│   └── visualization.py
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```

## ML Pipeline Design

1. **Data preprocessing**
   - Handle missing/dirty values (`TotalCharges` numeric conversion).
   - Label encode binary columns (`gender`, `Partner`, `Dependents`, etc.).
   - One-hot encode non-binary categorical features.
   - Standard scale numeric fields.
2. **Feature engineering**
   - Correlation-based filtering via custom transformer (`CorrelationSelector`).
3. **Imbalance handling**
   - SMOTE in an imblearn pipeline.
4. **Modeling**
   - RandomizedSearchCV-tuned XGBoost as primary production model.
   - Benchmark comparison against strong tabular baselines.
5. **Validation**
   - Stratified train-test split.
   - 5-fold stratified cross-validation.
6. **Evaluation metrics**
   - Accuracy, Precision, Recall, F1-score, ROC-AUC, PR-AUC, Brier score.
   - Model-specific optimal threshold from precision-recall trade-off.
7. **Explainability**
   - SHAP local and global importance.
8. **Model persistence**
   - Joblib pipeline + metadata for backend serving.

## Why XGBoost

- Handles mixed tabular features effectively.
- Strong performance on churn-style imbalanced business datasets.
- Supports non-linear interactions crucial for retention behavior modeling.
- Compatible with SHAP TreeExplainer for transparent decisions.

## Business Impact

- Identifies likely churners before they leave.
- Prioritizes intervention with **Low / Medium / High** risk segmentation.
- Provides "why churn" factors for trust and operations.
- Converts model output into actionable retention strategies for customer success teams.

## Setup

### 1) Create environment and install dependencies

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
```

### 2) Add dataset

Place either dataset format:

```text
data/Telco-Customer-Churn.csv
or
data/Telco_customer_churn.xlsx
```

### 3) Train model and generate artifacts

```bash
python scripts/train.py
```

This generates:
- `models/xgb_churn_pipeline.joblib`
- `models/metrics.json`
- `models/feature_metadata.json`
- `reports/plots/*.png`
- `backend/artifacts/*` (inference-ready assets)

### 4) Run backend API

```bash
python app.py
```

API docs:
- Swagger: `http://localhost:8000/docs`

### 5) Run frontend

Open `frontend/index.html` in browser.

> Ensure backend is running on `http://localhost:8000`.

## API Endpoints

- `GET /health` - health check
- `GET /dashboard` - chart-ready dashboard payload
- `GET /model/importance` - global SHAP importance
- `GET /model/benchmark` - model benchmark metrics for dashboard comparison
- `POST /predict` - single customer prediction with:
  - churn label
  - churn probability
  - risk segment
  - SHAP key factors
  - retention recommendations
- `POST /predict/bulk` - CSV batch scoring

## Deployment

### Docker

```bash
docker compose up --build
```

### Render/Heroku Ready Notes

- Procfile can be added as:
  - `web: uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- Ensure model artifacts are generated during build or provided in mounted storage.

## Research-Level Extensions (Optional Next)

- Hyperparameter optimization with Optuna.
- Drift detection and automated retraining.
- Counterfactual explanations for retention simulation.
- A/B testing framework for retention interventions.
