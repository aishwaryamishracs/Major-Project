from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import io
import secrets

from backend.services.inference import ChurnInferenceService


ARTIFACT_DIR = Path(__file__).resolve().parent / "artifacts"
FRONTEND_DIR = Path(__file__).resolve().parents[1] / "frontend"
service = ChurnInferenceService(artifact_dir=ARTIFACT_DIR)

app = FastAPI(
    title="Customer Churn Intelligence API",
    description="Research-grade churn prediction API with SHAP explainability and retention recommendations.",
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/assets", StaticFiles(directory=FRONTEND_DIR), name="assets")

DEMO_USER = "admin"
DEMO_PASSWORD = "admin"


class CustomerPayload(BaseModel):
    Latitude: float = 0.0
    Longitude: float = 0.0
    gender: int = Field(..., ge=0, le=1)
    SeniorCitizen: int
    Partner: int = Field(..., ge=0, le=1)
    Dependents: int = Field(..., ge=0, le=1)
    tenure: int = Field(..., ge=0)
    PhoneService: int = Field(..., ge=0, le=1)
    MultipleLines: str
    InternetService: str
    OnlineSecurity: str
    OnlineBackup: str
    DeviceProtection: str
    TechSupport: str
    StreamingTV: str
    StreamingMovies: str
    Contract: str
    PaperlessBilling: int = Field(..., ge=0, le=1)
    PaymentMethod: str
    MonthlyCharges: float
    TotalCharges: float


@app.get("/health")
def health() -> Dict[str, str]:
    return {"status": "ok"}


class LoginPayload(BaseModel):
    username: str
    password: str


@app.post("/api/auth/login")
def login(payload: LoginPayload) -> Dict[str, str]:
    if payload.username == DEMO_USER and payload.password == DEMO_PASSWORD:
        return {"token": secrets.token_urlsafe(24), "username": payload.username}
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.get("/")
def serve_frontend() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "signin.html")


@app.get("/dashboard")
def dashboard_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "dashboard.html")


@app.get("/prediction")
def prediction_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "prediction.html")


@app.get("/future")
def future_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "future.html")


@app.get("/comparison")
def comparison_page() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "comparison.html")


@app.get("/api/dashboard")
def dashboard_data() -> Dict[str, Any]:
    return service.dashboard_data


@app.get("/api/model/importance")
def model_importance() -> Dict[str, Any]:
    return {"global_shap_importance": service.feature_meta["shap_global_importance"]}


@app.get("/api/model/benchmark")
def model_benchmark() -> Dict[str, Any]:
    return {
        "primary_model": "xgboost_tuned_calibrated",
        "benchmark": service.metrics.get("model_benchmark", {}),
    }


@app.post("/api/predict")
def predict(payload: CustomerPayload) -> Dict[str, Any]:
    return service.predict_one(payload.model_dump())


@app.post("/api/predict/bulk")
async def predict_bulk(file: UploadFile = File(...)) -> Dict[str, List[Dict[str, Any]]]:
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file.")
    try:
        df = pd.read_csv(file.file)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {exc}") from exc
    return {"results": service.predict_bulk(df)}


@app.post("/api/predict/bulk/report")
async def bulk_report(file: UploadFile = File(...)) -> StreamingResponse:
    """
    Upload CSV -> returns a downloadable scored CSV with:
    prediction, churn_probability, risk_segment, churn_within_4_months_probability
    """
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a CSV file.")
    try:
        df = pd.read_csv(file.file)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV: {exc}") from exc

    results = service.predict_bulk(df)
    out = df.copy()
    out["prediction"] = [r["prediction"] for r in results]
    out["churn_probability"] = [r["churn_probability"] for r in results]
    out["risk_segment"] = [r["risk_segment"] for r in results]
    out["churn_within_4_months_probability"] = [r["churn_within_4_months_probability"] for r in results]

    buf = io.StringIO()
    out.to_csv(buf, index=False)
    buf.seek(0)
    headers = {"Content-Disposition": "attachment; filename=churn_scored_report.csv"}
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv", headers=headers)
