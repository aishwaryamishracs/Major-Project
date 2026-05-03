from __future__ import annotations

import json
from pathlib import Path
import sys

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from imblearn.pipeline import Pipeline as ImbPipeline
from sklearn.calibration import CalibratedClassifierCV
from sklearn.base import clone
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import RandomizedSearchCV, StratifiedKFold, cross_validate, train_test_split
from xgboost import XGBClassifier
import xgboost as xgb

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from utils.config import (
    BACKEND_ARTIFACT_DIR,
    DASHBOARD_DATA_FILE,
    EXTERNAL_ADVANCED_DATA_PATH,
    DATA_PATH,
    ADVANCED_DATA_PATH,
    FEATURE_META_FILE,
    METRICS_FILE,
    MODEL_DIR,
    MODEL_FILE,
    PLOT_DIR,
)
from utils.preprocessing import CorrelationSelector, build_preprocessor, extract_feature_names, load_telco_data
from utils.visualization import create_eda_artifacts, save_dashboard_data


def resolve_dataset_path() -> Path:
    candidates = [ADVANCED_DATA_PATH, EXTERNAL_ADVANCED_DATA_PATH, DATA_PATH]
    for path in candidates:
        if path.exists():
            return path
    raise FileNotFoundError(
        f"No dataset found. Checked: {[str(p) for p in candidates]}"
    )


def _load_raw_df(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".xlsx":
        return pd.read_excel(path)
    return pd.read_csv(path)


def optimize_threshold(y_true: np.ndarray, y_prob: np.ndarray) -> tuple[float, float]:
    precision, recall, thresholds = precision_recall_curve(y_true, y_prob)
    f1_scores = (2 * precision * recall) / np.clip(precision + recall, 1e-8, None)
    best_idx = int(np.argmax(f1_scores[:-1])) if len(thresholds) else 0
    threshold = float(thresholds[best_idx]) if len(thresholds) else 0.5
    return threshold, float(f1_scores[best_idx])


def build_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float) -> dict:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred)
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred)),
        "recall": float(recall_score(y_true, y_pred)),
        "f1": float(f1_score(y_true, y_pred)),
        "roc_auc": float(roc_auc_score(y_true, y_prob)),
        "pr_auc": float(average_precision_score(y_true, y_prob)),
        "brier_score": float(brier_score_loss(y_true, y_prob)),
        "confusion_matrix": cm.tolist(),
    }


def main() -> None:
    dataset_path = resolve_dataset_path()
    print(f"Using dataset: {dataset_path}")

    bundle = load_telco_data(str(dataset_path))
    raw_df = _load_raw_df(dataset_path)
    eda_payload = create_eda_artifacts(raw_df, PLOT_DIR)
    save_dashboard_data(eda_payload, DASHBOARD_DATA_FILE)

    X_train, X_test, y_train, y_test = train_test_split(
        bundle.X, bundle.y, test_size=0.2, random_state=42, stratify=bundle.y
    )

    preprocessor = build_preprocessor(bundle.numeric_cols, bundle.categorical_cols)
    selector = CorrelationSelector(threshold=0.01)
    xgb_model = XGBClassifier(
        n_estimators=350,
        learning_rate=0.05,
        max_depth=4,
        subsample=0.9,
        colsample_bytree=0.8,
        min_child_weight=2,
        reg_alpha=0.2,
        reg_lambda=2.0,
        base_score=0.5,
        tree_method="hist",
        n_jobs=1,
        random_state=42,
        eval_metric="logloss",
    )
    base_pipeline = ImbPipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("selector", selector),
            ("smote", SMOTE(random_state=42)),
            ("model", xgb_model),
        ]
    )

    param_distributions = {
        "model__n_estimators": [240, 320, 420, 520],
        "model__max_depth": [3, 4, 5, 6],
        "model__learning_rate": [0.02, 0.04, 0.06, 0.08],
        "model__subsample": [0.75, 0.85, 0.95],
        "model__colsample_bytree": [0.6, 0.8, 1.0],
        "model__min_child_weight": [1, 2, 4],
        "model__gamma": [0.0, 0.1, 0.2],
    }
    search = RandomizedSearchCV(
        estimator=base_pipeline,
        param_distributions=param_distributions,
        n_iter=16,
        scoring="roc_auc",
        cv=3,
        random_state=42,
        n_jobs=1,
        verbose=1,
    )
    search.fit(X_train, y_train)
    best_pipeline = search.best_estimator_

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_scores = cross_validate(
        best_pipeline,
        X_train,
        y_train,
        cv=cv,
        scoring=["accuracy", "precision", "recall", "f1", "roc_auc", "average_precision"],
        return_train_score=False,
    )

    best_pipeline.fit(X_train, y_train)
    calibrated = CalibratedClassifierCV(best_pipeline, method="isotonic", cv=3)
    calibrated.fit(X_train, y_train)

    y_prob = calibrated.predict_proba(X_test)[:, 1]
    optimal_threshold, threshold_f1 = optimize_threshold(y_test.values, y_prob)
    primary_eval = build_metrics(y_test.values, y_prob, optimal_threshold)

    # Benchmark alternatives while keeping XGBoost as primary production model.
    benchmark_pipelines = {
        "xgboost_tuned_calibrated": calibrated,
        "random_forest": ImbPipeline(
            steps=[
                ("preprocessor", clone(preprocessor)),
                ("selector", CorrelationSelector(threshold=0.01)),
                ("smote", SMOTE(random_state=42)),
                (
                    "model",
                    RandomForestClassifier(
                        n_estimators=320,
                        max_depth=10,
                        min_samples_leaf=3,
                        random_state=42,
                        n_jobs=-1,
                    ),
                ),
            ]
        ),
        "hist_gradient_boosting": ImbPipeline(
            steps=[
                ("preprocessor", clone(preprocessor)),
                ("selector", CorrelationSelector(threshold=0.01)),
                ("smote", SMOTE(random_state=42)),
                (
                    "model",
                    HistGradientBoostingClassifier(
                        learning_rate=0.06,
                        max_depth=6,
                        max_iter=260,
                        random_state=42,
                    ),
                ),
            ]
        ),
        "logistic_regression": ImbPipeline(
            steps=[
                ("preprocessor", clone(preprocessor)),
                ("selector", CorrelationSelector(threshold=0.01)),
                ("smote", SMOTE(random_state=42)),
                ("model", LogisticRegression(max_iter=500, solver="lbfgs")),
            ]
        ),
    }
    benchmark_results = {}
    for name, estimator in benchmark_pipelines.items():
        if name != "xgboost_tuned_calibrated":
            estimator.fit(X_train, y_train)
        model_probs = estimator.predict_proba(X_test)[:, 1]
        th, th_f1 = optimize_threshold(y_test.values, model_probs)
        model_metrics = build_metrics(y_test.values, model_probs, th)
        model_metrics["optimal_threshold"] = th
        model_metrics["optimal_threshold_f1"] = th_f1
        benchmark_results[name] = model_metrics

    metrics = {
        "dataset_path": str(dataset_path),
        "test_accuracy": primary_eval["accuracy"],
        "test_precision": primary_eval["precision"],
        "test_recall": primary_eval["recall"],
        "test_f1": primary_eval["f1"],
        "test_roc_auc": primary_eval["roc_auc"],
        "test_pr_auc": primary_eval["pr_auc"],
        "test_brier_score": primary_eval["brier_score"],
        "optimal_threshold": optimal_threshold,
        "optimal_threshold_f1": threshold_f1,
        "confusion_matrix": primary_eval["confusion_matrix"],
        "cross_val_mean": {k: float(np.mean(v)) for k, v in cv_scores.items() if k.startswith("test_")},
        "cross_val_std": {k: float(np.std(v)) for k, v in cv_scores.items() if k.startswith("test_")},
        "best_params": search.best_params_,
        "classification_report": classification_report(
            y_test, (y_prob >= optimal_threshold).astype(int), output_dict=True
        ),
        "model_benchmark": benchmark_results,
    }

    transformed_train = best_pipeline.named_steps["preprocessor"].transform(X_train)
    feature_names = extract_feature_names(best_pipeline.named_steps["preprocessor"])
    selector_mask = best_pipeline.named_steps["selector"].support_mask_
    selected_feature_names = [name for i, name in enumerate(feature_names) if selector_mask[i]]

    transformed_test = best_pipeline.named_steps["selector"].transform(
        best_pipeline.named_steps["preprocessor"].transform(X_test)
    )
    booster = best_pipeline.named_steps["model"].get_booster()
    shap_values = booster.predict(
        xgb.DMatrix(transformed_test[:300]),
        pred_contribs=True,
    )[:, :-1]
    mean_abs_shap = np.abs(shap_values).mean(axis=0)
    top_idx = np.argsort(mean_abs_shap)[::-1][:15]
    shap_summary = [
        {"feature": selected_feature_names[i], "importance": float(mean_abs_shap[i])} for i in top_idx
    ]

    # Feature importance plot for model interpretation.
    plt.figure(figsize=(10, 6))
    sorted_idx = np.argsort(best_pipeline.named_steps["model"].feature_importances_)[::-1][:20]
    plt.barh(
        [selected_feature_names[i] for i in sorted_idx][::-1],
        best_pipeline.named_steps["model"].feature_importances_[sorted_idx][::-1],
    )
    plt.title("Top Feature Importance - XGBoost")
    plt.xlabel("Importance")
    plt.tight_layout()
    PLOT_DIR.mkdir(parents=True, exist_ok=True)
    plt.savefig(PLOT_DIR / "feature_importance.png")
    plt.close()

    # Model benchmark chart for research comparison.
    benchmark_df = (
        pd.DataFrame(benchmark_results).T.reset_index().rename(columns={"index": "model"})
    )
    plt.figure(figsize=(10, 6))
    x = np.arange(len(benchmark_df))
    width = 0.25
    plt.bar(x - width, benchmark_df["roc_auc"], width=width, label="ROC-AUC")
    plt.bar(x, benchmark_df["pr_auc"], width=width, label="PR-AUC")
    plt.bar(x + width, benchmark_df["f1"], width=width, label="F1")
    plt.xticks(x, benchmark_df["model"], rotation=20, ha="right")
    plt.title("Model Benchmark Comparison")
    plt.ylabel("Score")
    plt.ylim(0.0, 1.0)
    plt.legend()
    plt.tight_layout()
    plt.savefig(PLOT_DIR / "model_benchmark.png")
    plt.close()

    # Reliability chart to inspect calibration quality.
    prob_bins = pd.cut(y_prob, bins=np.linspace(0.0, 1.0, 11), include_lowest=True)
    calibration_df = pd.DataFrame({"bin": prob_bins, "y_true": y_test.values, "y_prob": y_prob})
    rel = calibration_df.groupby("bin", observed=False).agg(obs_rate=("y_true", "mean"), pred_mean=("y_prob", "mean"))
    plt.figure(figsize=(6, 6))
    plt.plot([0, 1], [0, 1], "--", color="gray")
    plt.plot(rel["pred_mean"], rel["obs_rate"], marker="o")
    plt.title("Calibration Curve")
    plt.xlabel("Mean Predicted Probability")
    plt.ylabel("Observed Churn Rate")
    plt.tight_layout()
    plt.savefig(PLOT_DIR / "calibration_curve.png")
    plt.close()

    feature_meta = {
        "numeric_cols": bundle.numeric_cols,
        "categorical_cols": bundle.categorical_cols,
        "selected_features": selected_feature_names,
        "shap_global_importance": shap_summary,
        "optimal_threshold": optimal_threshold,
        "background_sample": transformed_train[:200].tolist(),
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    BACKEND_ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(calibrated, MODEL_FILE)
    joblib.dump(calibrated, BACKEND_ARTIFACT_DIR / "xgb_churn_pipeline.joblib")

    with METRICS_FILE.open("w", encoding="utf-8") as fp:
        json.dump(metrics, fp, indent=2)
    with FEATURE_META_FILE.open("w", encoding="utf-8") as fp:
        json.dump(feature_meta, fp, indent=2)
    with (BACKEND_ARTIFACT_DIR / "metrics.json").open("w", encoding="utf-8") as fp:
        json.dump(metrics, fp, indent=2)
    with (BACKEND_ARTIFACT_DIR / "feature_metadata.json").open("w", encoding="utf-8") as fp:
        json.dump(feature_meta, fp, indent=2)
    with (BACKEND_ARTIFACT_DIR / "dashboard_data.json").open("w", encoding="utf-8") as fp:
        json.dump(eda_payload, fp, indent=2)

    print("Training complete.")
    print(f"Model saved to: {MODEL_FILE}")
    print(f"Metrics saved to: {METRICS_FILE}")


if __name__ == "__main__":
    main()
