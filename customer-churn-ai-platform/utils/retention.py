from __future__ import annotations

from typing import List


def recommend_actions(probability: float, top_factors: List[str]) -> List[str]:
    actions = []
    factors = " ".join(top_factors).lower()

    if probability >= 0.7:
        actions.append("Trigger priority retention workflow with account manager outreach.")
        actions.append("Offer personalized 10-15% contract renewal discount.")
    elif probability >= 0.4:
        actions.append("Launch proactive engagement campaign with loyalty offers.")
    else:
        actions.append("Continue standard nurture flow and monitor satisfaction trends.")

    if "month-to-month" in factors or "contract" in factors:
        actions.append("Promote annual contract with incentive to reduce voluntary churn.")
    if "techsupport" in factors:
        actions.append("Bundle premium technical support for 60-day trial period.")
    if "onlinesecurity" in factors:
        actions.append("Offer online security add-on with onboarding walkthrough.")
    if "monthlycharges" in factors:
        actions.append("Recommend right-sized plan to optimize monthly bill.")
    if "tenure" in factors:
        actions.append("Schedule lifecycle campaign focused on first-year retention milestones.")

    return actions[:5]
