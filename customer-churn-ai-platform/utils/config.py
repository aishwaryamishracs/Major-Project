from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT_DIR / "data" / "Telco-Customer-Churn.csv"
ADVANCED_DATA_PATH = ROOT_DIR / "data" / "Telco_customer_churn.xlsx"
EXTERNAL_ADVANCED_DATA_PATH = Path(r"C:\Users\Dhruv\Downloads\archive (25)\Telco_customer_churn.xlsx")
MODEL_DIR = ROOT_DIR / "models"
REPORT_DIR = ROOT_DIR / "reports"
PLOT_DIR = REPORT_DIR / "plots"
BACKEND_ARTIFACT_DIR = ROOT_DIR / "backend" / "artifacts"

MODEL_FILE = MODEL_DIR / "xgb_churn_pipeline.joblib"
METRICS_FILE = MODEL_DIR / "metrics.json"
FEATURE_META_FILE = MODEL_DIR / "feature_metadata.json"
DASHBOARD_DATA_FILE = REPORT_DIR / "dashboard_data.json"
