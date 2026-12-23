"""Faithful linear-feature explainability derived directly from trained TF-IDF models."""

from dataclasses import dataclass
from typing import Any

import numpy as np

from app.ai.preprocessing import combine_title_and_description


@dataclass(frozen=True)
class FeatureContribution:
    feature: str
    weight: float


def _extract_feature_names(vectorizer: Any) -> list[str]:
    try:
        return [str(name) for name in vectorizer.get_feature_names_out()]
    except Exception:
        return []


def _extract_class_weights(estimator: Any, target_class: str) -> np.ndarray | None:
    classes = [str(c) for c in getattr(estimator, "classes_", [])]
    if target_class not in classes:
        return None
    class_idx = classes.index(target_class)

    # 1. Standard linear classifier (e.g. LogisticRegression, LinearSVC)
    if hasattr(estimator, "coef_"):
        coef = np.asarray(estimator.coef_)
        if coef.ndim == 2:
            if coef.shape[0] == 1 and len(classes) == 2:
                return coef[0] if class_idx == 1 else -coef[0]
            return coef[class_idx]

    # 2. CalibratedClassifierCV wrapping LinearSVC or LogisticRegression
    calibrated = getattr(estimator, "calibrated_classifiers_", None)
    if calibrated:
        collected: list[np.ndarray] = []
        for cal_clf in calibrated:
            inner = getattr(cal_clf, "estimator", None)
            if inner is None:
                continue
            w = _extract_class_weights(inner, target_class)
            if w is not None:
                collected.append(w)
        if collected:
            return np.mean(np.vstack(collected), axis=0)

    # 3. MultinomialNB log-probability contrast against remaining classes
    if hasattr(estimator, "feature_log_prob_"):
        log_probs = np.asarray(estimator.feature_log_prob_)
        target_lp = log_probs[class_idx]
        other_mask = np.ones(log_probs.shape[0], dtype=bool)
        other_mask[class_idx] = False
        if np.any(other_mask):
            return target_lp - np.mean(log_probs[other_mask], axis=0)
        return target_lp

    return None


def extract_top_contributing_features(
    *,
    pipeline: Any | None,
    title: str,
    description: str,
    target_class: str | None,
    max_features: int = 8,
) -> list[FeatureContribution]:
    """Compute real non-zero TF-IDF * weight feature attributions for a prediction."""
    if pipeline is None or not target_class:
        return []

    features_step = getattr(pipeline, "named_steps", {}).get("features")
    clf_step = getattr(pipeline, "named_steps", {}).get("classifier")
    if features_step is None or clf_step is None:
        return []

    text = combine_title_and_description(title, description)
    x_vec = features_step.transform([text])
    weights = _extract_class_weights(clf_step, target_class)
    if weights is None:
        return []

    names = _extract_feature_names(features_step)
    if not names or len(names) != len(weights):
        return []

    nz_indices = x_vec.nonzero()[1]
    if len(nz_indices) == 0:
        return []

    scored_word: list[FeatureContribution] = []
    scored_char: list[FeatureContribution] = []
    for idx in nz_indices:
        val = float(x_vec[0, idx])
        contrib = val * float(weights[idx])
        if contrib <= 0:
            continue
        raw_name = names[idx]
        if raw_name.startswith("word__"):
            clean_tok = raw_name.removeprefix("word__")
            scored_word.append(FeatureContribution(feature=clean_tok, weight=round(contrib, 4)))
        elif raw_name.startswith("char__"):
            clean_tok = raw_name.removeprefix("char__").strip()
            if len(clean_tok) >= 3:
                scored_char.append(
                    FeatureContribution(feature=clean_tok, weight=round(contrib, 4))
                )

    scored_word.sort(key=lambda item: item.weight, reverse=True)
    if len(scored_word) >= 3:
        return scored_word[:max_features]

    scored_char.sort(key=lambda item: item.weight, reverse=True)
    seen = {item.feature for item in scored_word}
    combined = list(scored_word)
    for item in scored_char:
        if item.feature not in seen:
            combined.append(item)
            seen.add(item.feature)
        if len(combined) >= max_features:
            break
    return combined[:max_features]
