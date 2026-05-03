from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


def create_eda_artifacts(df: pd.DataFrame, output_dir: Path) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")
    working_df = df.copy()
    working_df = working_df.rename(
        columns={
            "Churn Label": "Churn",
            "Monthly Charges": "MonthlyCharges",
            "Tenure Months": "tenure",
        }
    )
    if "Churn" not in working_df.columns and "Churn Value" in working_df.columns:
        working_df["Churn"] = working_df["Churn Value"].map({0: "No", 1: "Yes"})
    if "Churn" in working_df.columns and pd.api.types.is_numeric_dtype(working_df["Churn"]):
        working_df["Churn"] = working_df["Churn"].map({0: "No", 1: "Yes"})

    # Churn distribution
    plt.figure(figsize=(7, 5))
    sns.countplot(data=working_df, x="Churn")
    plt.title("Churn Distribution")
    churn_plot = output_dir / "churn_distribution.png"
    plt.savefig(churn_plot, bbox_inches="tight")
    plt.close()

    # Contract type vs churn
    plt.figure(figsize=(9, 6))
    contract_ct = pd.crosstab(working_df["Contract"], working_df["Churn"], normalize="index") * 100
    contract_ct.plot(kind="bar", stacked=True, ax=plt.gca())
    plt.title("Contract Type vs Churn (%)")
    plt.ylabel("Percentage")
    contract_plot = output_dir / "contract_vs_churn.png"
    plt.savefig(contract_plot, bbox_inches="tight")
    plt.close()

    # Monthly charges vs churn
    plt.figure(figsize=(9, 6))
    sns.boxplot(data=working_df, x="Churn", y="MonthlyCharges")
    plt.title("Monthly Charges vs Churn")
    charges_plot = output_dir / "monthly_charges_vs_churn.png"
    plt.savefig(charges_plot, bbox_inches="tight")
    plt.close()

    # Tenure analysis
    plt.figure(figsize=(9, 6))
    sns.histplot(
        data=working_df,
        x="tenure",
        hue="Churn",
        bins=30,
        kde=True,
        stat="density",
        common_norm=False,
    )
    plt.title("Tenure Analysis by Churn")
    tenure_plot = output_dir / "tenure_analysis.png"
    plt.savefig(tenure_plot, bbox_inches="tight")
    plt.close()

    dashboard_payload = {
        "churn_distribution": working_df["Churn"].value_counts().sort_index().to_dict(),
        "contract_churn": pd.crosstab(working_df["Contract"], working_df["Churn"]).reset_index().to_dict(orient="records"),
        "monthly_charges": {
            "no_churn": working_df.loc[working_df["Churn"] == "No", "MonthlyCharges"].tolist(),
            "churn": working_df.loc[working_df["Churn"] == "Yes", "MonthlyCharges"].tolist(),
        },
        "tenure_stats": working_df.groupby("Churn")["tenure"].describe().reset_index().to_dict(orient="records"),
    }
    return dashboard_payload


def save_dashboard_data(data: dict, output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fp:
        json.dump(data, fp, indent=2)
