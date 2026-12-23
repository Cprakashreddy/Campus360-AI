"""Complaint category classification using local Scikit-learn pipelines."""

from dataclasses import dataclass

from app.ai.model_registry import LoadedAIArtifacts
from app.ai.preprocessing import combine_title_and_description


@dataclass(frozen=True)
class AlternativeCategoryPrediction:
    category: str
    confidence: float


@dataclass(frozen=True)
class CategoryPredictionResult:
    available: bool
    predicted_category: str | None
    confidence: float | None
    alternatives: tuple[AlternativeCategoryPrediction, ...]
    model_name: str
    model_version: str


def predict_category(
    *,
    title: str,
    description: str,
    artifacts: LoadedAIArtifacts,
    top_k_alternatives: int = 3,
) -> CategoryPredictionResult:
    """Predict primary category with calibrated probabilities and alternatives."""
    if not artifacts.category_ready or artifacts.category_pipeline is None:
        return CategoryPredictionResult(
            available=False,
            predicted_category=None,
            confidence=None,
            alternatives=(),
            model_name="unavailable",
            model_version=artifacts.model_version,
        )

    pipeline = artifacts.category_pipeline
    text = combine_title_and_description(title, description)
    probs = pipeline.predict_proba([text])[0]
    classes = [str(c) for c in pipeline.classes_]

    ranked = sorted(
        zip(classes, [float(p) for p in probs]),
        key=lambda item: item[1],
        reverse=True,
    )
    top_cat, top_conf = ranked[0]
    alts = tuple(
        AlternativeCategoryPrediction(category=cat, confidence=round(conf, 4))
        for cat, conf in ranked[1 : 1 + top_k_alternatives]
    )

    model_info = artifacts.manifest.get("category_model", {})
    return CategoryPredictionResult(
        available=True,
        predicted_category=top_cat,
        confidence=round(top_conf, 4),
        alternatives=alts,
        model_name=str(model_info.get("selected_model_name") or "scikit_learn_classifier"),
        model_version=artifacts.model_version,
    )
