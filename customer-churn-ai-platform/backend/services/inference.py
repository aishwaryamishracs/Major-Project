from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from utils.preprocessing import risk_bucket
from utils.retention import recommend_actions


class ChurnInferenceService:
    def __init__(self, artifact_dir: Path):
        self.artifact_dir = artifact_dir
        self.model = joblib.load(artifact_dir / "xgb_churn_pipeline.joblib")
        with (artifact_dir / "feature_metadata.json").open("r", encoding="utf-8") as fp:
            self.feature_meta = json.load(fp)
        with (artifact_dir / "dashboard_data.json").open("r", encoding="utf-8") as fp:
            self.dashboard_data = json.load(fp)
        with (artifact_dir / "metrics.json").open("r", encoding="utf-8") as fp:
            self.metrics = json.load(fp)

        self.selected_features = self.feature_meta["selected_features"]
        self.optimal_threshold = float(self.feature_meta.get("optimal_threshold", 0.5))
        self.base_pipeline = self._resolve_base_pipeline()
        self.booster = self.base_pipeline.named_steps["model"].get_booster()

    def _resolve_base_pipeline(self):
        if hasattr(self.model, "named_steps"):
            return self.model
        if hasattr(self.model, "calibrated_classifiers_") and self.model.calibrated_classifiers_:
            return self.model.calibrated_classifiers_[0].estimator
        raise RuntimeError("Unable to resolve base pipeline from loaded model artifact.")

    def _align_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Make incoming data compatible with the trained pipeline.
        - Adds missing numeric columns with 0
        - Adds missing categorical columns with "Unknown"
        - Drops extra columns
        """
        numeric_cols = list(self.feature_meta.get("numeric_cols", []))
        categorical_cols = list(self.feature_meta.get("categorical_cols", []))
        required = numeric_cols + categorical_cols

        out = df.copy()
        for col in numeric_cols:
            if col not in out.columns:
                out[col] = 0.0
        for col in categorical_cols:
            if col not in out.columns:
                out[col] = "Unknown"

        out = out[required]
        return out

    def _predict_core(self, payload_df: pd.DataFrame) -> List[Dict[str, Any]]:
        payload_df = self._align_features(payload_df)
        probs = self.model.predict_proba(payload_df)[:, 1]
        classes = (probs >= self.optimal_threshold).astype(int)

        transformed = self.base_pipeline.named_steps["selector"].transform(
            self.base_pipeline.named_steps["preprocessor"].transform(payload_df)
        )
        shap_values = self.booster.predict(xgb.DMatrix(transformed), pred_contribs=True)[:, :-1]
        output = []
        for idx in range(len(payload_df)):
            row_shap = shap_values[idx]
            top_i = np.argsort(np.abs(row_shap))[::-1][:5]
            top_factors = [
                {"feature": self.selected_features[i], "impact": float(row_shap[i])} for i in top_i
            ]
            factor_names = [item["feature"] for item in top_factors]
            probability = float(probs[idx])
            output.append(
                {
                    "prediction": "Churn" if classes[idx] == 1 else "No Churn",
                    "churn_probability": probability,
                    "risk_segment": risk_bucket(probability),
                    "key_factors": top_factors,
                    "retention_recommendations": recommend_actions(probability, factor_names),
                }
            )
        return output

    def forecast_next_months(self, payload_df: pd.DataFrame, months: int = 4) -> Dict[str, Any]:
        """
        Rolling-window forecasting for the next N months.

        For Telco-style snapshot datasets (no transaction timeline), we approximate future state by:
        - increasing tenure by +m months
        - increasing TotalCharges by MonthlyCharges * m when available

        Returns:
          - per_customer: list of forecast arrays
          - expected_churn_count_by_month: sum of churn probabilities across customers per month
        """
        df0 = self._align_features(payload_df)
        monthly = df0["MonthlyCharges"] if "MonthlyCharges" in df0.columns else pd.Series([0.0] * len(df0))
        total = df0["TotalCharges"] if "TotalCharges" in df0.columns else pd.Series([0.0] * len(df0))
        tenure = df0["tenure"] if "tenure" in df0.columns else pd.Series([0] * len(df0))

        per_customer: List[List[Dict[str, Any]]] = []
        month_sums = np.zeros(months, dtype=float)

        for idx in range(len(df0)):
            base_row = df0.iloc[[idx]].copy()
            customer_forecast: List[Dict[str, Any]] = []
            for m in range(1, months + 1):
                row_m = base_row.copy()
                if "tenure" in row_m.columns:
                    row_m.loc[:, "tenure"] = int(tenure.iloc[idx]) + m
                if "TotalCharges" in row_m.columns and "MonthlyCharges" in row_m.columns:
                    row_m.loc[:, "TotalCharges"] = float(total.iloc[idx]) + float(monthly.iloc[idx]) * m

                prob_m = float(self.model.predict_proba(row_m)[:, 1][0])
                month_sums[m - 1] += prob_m
                customer_forecast.append({"month_ahead": m, "churn_probability": prob_m})
            per_customer.append(customer_forecast)

        return {
            "per_customer": per_customer,
            "expected_churn_count_by_month": [
                {"month_ahead": i + 1, "expected_churn_customers": float(month_sums[i])} for i in range(months)
            ],
        }

    @staticmethod
    def expected_churn_within_horizon(forecast: List[Dict[str, Any]]) -> float:
        """
        Convert per-month churn probabilities into "churn within horizon" probability
        assuming month-to-month independence: 1 - Π(1-p_m).
        """
        survival = 1.0
        for p in forecast:
            survival *= (1.0 - float(p["churn_probability"]))
        return float(1.0 - survival)

    def predict_one(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        df = pd.DataFrame([payload])
        base = self._predict_core(df)[0]
        forecast = self.forecast_next_months(df, months=4)["per_customer"][0]
        base["forecast_next_4_months"] = forecast
        base["churn_within_4_months_probability"] = self.expected_churn_within_horizon(forecast)
        return base

    def predict_bulk(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        base_results = self._predict_core(df)
        forecast_pack = self.forecast_next_months(df, months=4)
        for i, item in enumerate(base_results):
            f = forecast_pack["per_customer"][i]
            item["forecast_next_4_months"] = f
            item["churn_within_4_months_probability"] = self.expected_churn_within_horizon(f)
        return base_results
