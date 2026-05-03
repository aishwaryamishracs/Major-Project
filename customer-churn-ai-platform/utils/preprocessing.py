from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


@dataclass
class DatasetBundle:
    X: pd.DataFrame
    y: pd.Series
    numeric_cols: List[str]
    categorical_cols: List[str]


def _read_data(path: str) -> pd.DataFrame:
    if path.lower().endswith(".xlsx"):
        return pd.read_excel(path)
    return pd.read_csv(path)


def load_telco_data(dataset_path: str) -> DatasetBundle:
    df = _read_data(dataset_path)
    df.columns = [col.strip() for col in df.columns]
    rename_map = {
        "customerID": "customer_id",
        "CustomerID": "customer_id",
        "Gender": "gender",
        "Senior Citizen": "SeniorCitizen",
        "Tenure Months": "tenure",
        "Phone Service": "PhoneService",
        "Multiple Lines": "MultipleLines",
        "Internet Service": "InternetService",
        "Online Security": "OnlineSecurity",
        "Online Backup": "OnlineBackup",
        "Device Protection": "DeviceProtection",
        "Tech Support": "TechSupport",
        "Streaming TV": "StreamingTV",
        "Streaming Movies": "StreamingMovies",
        "Paperless Billing": "PaperlessBilling",
        "Monthly Charges": "MonthlyCharges",
        "Total Charges": "TotalCharges",
        "Payment Method": "PaymentMethod",
        "Churn Label": "Churn",
    }
    df = df.rename(columns=rename_map)
    for removable in ["customer_id", "Count", "Country", "State", "City", "Zip Code", "Lat Long"]:
        if removable in df.columns:
            df = df.drop(columns=[removable])
    # Remove potential post-outcome leakage columns.
    leakage_cols = ["Churn Score", "Churn Reason", "CLTV"]
    for col in leakage_cols:
        if col in df.columns:
            df = df.drop(columns=[col])

    if "TotalCharges" in df.columns:
        df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
        df["TotalCharges"] = df["TotalCharges"].fillna(df["TotalCharges"].median())

    if "Churn" in df.columns:
        if pd.api.types.is_numeric_dtype(df["Churn"]):
            df["Churn"] = pd.to_numeric(df["Churn"], errors="coerce").fillna(0).astype(int)
        else:
            df["Churn"] = df["Churn"].map({"No": 0, "Yes": 1}).astype(int)
    elif "Churn Value" in df.columns:
        df["Churn"] = pd.to_numeric(df["Churn Value"], errors="coerce").fillna(0).astype(int)
    else:
        raise ValueError("Unable to locate churn target column.")
    for target_alias in ["Churn Value", "Churn Label"]:
        if target_alias in df.columns:
            df = df.drop(columns=[target_alias])

    # Label-encode common binary columns before one-hot for mixed strategy encoding.
    binary_maps = {
        "gender": {"Female": 0, "Male": 1},
        "Gender": {"Female": 0, "Male": 1},
        "Partner": {"No": 0, "Yes": 1},
        "Dependents": {"No": 0, "Yes": 1},
        "PhoneService": {"No": 0, "Yes": 1},
        "PaperlessBilling": {"No": 0, "Yes": 1},
        "SeniorCitizen": {"No": 0, "Yes": 1},
    }
    for col, mapping in binary_maps.items():
        if col in df.columns:
            df[col] = df[col].map(mapping).fillna(0).astype(int)

    y = df["Churn"]
    X = df.drop(columns=["Churn"])

    numeric_cols = X.select_dtypes(include=["number"]).columns.tolist()
    categorical_cols = X.select_dtypes(exclude=["number"]).columns.tolist()
    return DatasetBundle(X=X, y=y, numeric_cols=numeric_cols, categorical_cols=categorical_cols)


def build_preprocessor(numeric_cols: List[str], categorical_cols: List[str]) -> ColumnTransformer:
    numeric_pipe = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
        ]
    )
    categorical_pipe = Pipeline(
        steps=[
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipe, numeric_cols),
            ("cat", categorical_pipe, categorical_cols),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


class CorrelationSelector(BaseEstimator, TransformerMixin):
    def __init__(self, threshold: float = 0.01):
        self.threshold = threshold
        self.selected_features_: List[str] = []
        self.support_mask_: np.ndarray | None = None

    def fit(self, X: np.ndarray, y: np.ndarray):
        df = pd.DataFrame(X)
        y_series = pd.Series(y)
        corrs = df.corrwith(y_series).abs().fillna(0.0)
        self.support_mask_ = corrs.values >= self.threshold
        if self.support_mask_.sum() == 0:
            top_k = min(20, len(corrs))
            self.support_mask_ = np.zeros(len(corrs), dtype=bool)
            self.support_mask_[np.argsort(corrs.values)[-top_k:]] = True
        self.selected_features_ = [str(i) for i in np.where(self.support_mask_)[0].tolist()]
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.support_mask_ is None:
            raise RuntimeError("CorrelationSelector must be fitted before transform.")
        return X[:, self.support_mask_]


def extract_feature_names(preprocessor: ColumnTransformer) -> List[str]:
    return preprocessor.get_feature_names_out().tolist()


def risk_bucket(probability: float) -> str:
    if probability >= 0.7:
        return "High"
    if probability >= 0.4:
        return "Medium"
    return "Low"
