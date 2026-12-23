"""Complaint priority prediction merged safely with deterministic emergency rules."""

from dataclasses import dataclass

from app.ai.model_registry import LoadedAIArtifacts
from app.ai.preprocessing import combine_title_and_description
from app.ai.safety_rules import SafetyEvaluationResult, merge_priority_with_safety
from app.models.enums import ComplaintPriority


@dataclass(frozen=True)
class PriorityPredictionResult:
    available: bool
    ml_predicted_priority: ComplaintPriority | None
    ml_confidence: float | None
    recommended_priority: ComplaintPriority
    overridden_by_safety_rule: bool
    model_name: str


def build_priority_feature_text(
    *,
    title: str,
    description: str,
    facility_type: str | None = None,
) -> str:
    """Format non-sensitive inference features (excludes PII and future outcomes)."""
    core = combine_title_and_description(title, description)
    if facility_type and facility_type.strip():
        ft_token = facility_type.strip().lower().replace(" ", "_")
        return f"facilitytype_{ft_token}. {core}"
    return core


def predict_priority(
    *,
    title: str,
    description: str,
    facility_type: str | None,
    safety_result: SafetyEvaluationResult,
    artifacts: LoadedAIArtifacts,
) -> PriorityPredictionResult:
    """Predict priority with calibrated probabilities and enforce safety override."""
    if not artifacts.priority_ready or artifacts.priority_pipeline is None:
        fallback_priority, overridden = merge_priority_with_safety(
            ComplaintPriority.MEDIUM, safety_result
        )
        return PriorityPredictionResult(
            available=False,
            ml_predicted_priority=None,
            ml_confidence=None,
            recommended_priority=fallback_priority,
            overridden_by_safety_rule=overridden,
            model_name="unavailable",
        )

    pipeline = artifacts.priority_pipeline
    feature_text = build_priority_feature_text(
        title=title, description=description, facility_type=facility_type
    )
    probs = pipeline.predict_proba([feature_text])[0]
    classes = [ComplaintPriority(str(c).lower()) for c in pipeline.classes_]
    ranked = sorted(
        zip(classes, [float(p) for p in probs]),
        key=lambda item: item[1],
        reverse=True,
    )
    ml_priority, ml_conf = ranked[0]
    final_priority, overridden = merge_priority_with_safety(ml_priority, safety_result)

    model_info = artifacts.manifest.get("priority_model", {})
    return PriorityPredictionResult(
        available=True,
        ml_predicted_priority=ml_priority,
        ml_confidence=round(ml_conf, 4),
        recommended_priority=final_priority,
        overridden_by_safety_rule=overridden,
        model_name=str(model_info.get("selected_model_name") or "scikit_learn_priority"),
    )
