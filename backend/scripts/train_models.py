"""Train and compare Scikit-learn models on scenario-disjoint splits; save winning CPU artifacts.

Usage (from backend/):
    python -m scripts.train_models
"""

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import joblib
from sklearn.calibration import CalibratedClassifierCV
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from app.ai.model_registry import reset_ai_model_cache
from app.ai.preprocessing import (
    build_multilingual_tfidf_union,
    combine_title_and_description,
)
from app.ai.priority_predictor import build_priority_feature_text
from app.core.config import BACKEND_DIR
from scripts.generate_training_data import DATASET_VERSION

DATASETS_DIR = BACKEND_DIR / "ml" / "datasets"
ARTIFACTS_DIR = BACKEND_DIR / "ml" / "artifacts"
RANDOM_SEED = 42
MODEL_VERSION = "c360-sklearn-v1.0.0"


def _load_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _build_candidates() -> list[tuple[str, Any]]:
    return [
        (
            "LogisticRegression",
            LogisticRegression(
                C=2.0,
                max_iter=1500,
                class_weight="balanced",
                random_state=RANDOM_SEED,
            ),
        ),
        (
            "CalibratedLinearSVC",
            CalibratedClassifierCV(
                estimator=LinearSVC(
                    C=1.0,
                    class_weight="balanced",
                    random_state=RANDOM_SEED,
                ),
                cv=3,
                method="sigmoid",
            ),
        ),
        (
            "MultinomialNB",
            MultinomialNB(alpha=0.3),
        ),
    ]


def _train_and_select_model(
    *,
    x_train: list[str],
    y_train: list[str],
    x_val: list[str],
    y_val: list[str],
    task_label: str,
) -> tuple[Pipeline, str, list[dict[str, Any]]]:
    comparison: list[dict[str, Any]] = []
    best_pipeline: Pipeline | None = None
    best_name = ""
    best_macro_f1 = -1.0

    for name, clf in _build_candidates():
        pipeline = Pipeline(
            [
                ("features", build_multilingual_tfidf_union()),
                ("classifier", clf),
            ]
        )
        # Fit strictly on training set only — zero leakage from val or test splits.
        pipeline.fit(x_train, y_train)
        val_preds = pipeline.predict(x_val)
        acc = float(accuracy_score(y_val, val_preds))
        macro_f1 = float(f1_score(y_val, val_preds, average="macro", zero_division=0))
        comparison.append(
            {
                "model_name": name,
                "val_accuracy": round(acc, 4),
                "val_macro_f1": round(macro_f1, 4),
            }
        )
        if macro_f1 > best_macro_f1:
            best_macro_f1 = macro_f1
            best_pipeline = pipeline
            best_name = name

    assert best_pipeline is not None
    print(f"[{task_label}] Validation model comparison: {comparison}")
    print(f"[{task_label}] Selected model: {best_name} (val_macro_f1={best_macro_f1:.4f})")
    return best_pipeline, best_name, comparison


def main() -> int:
    train_rows = _load_csv_rows(DATASETS_DIR / "train.csv")
    val_rows = _load_csv_rows(DATASETS_DIR / "val.csv")

    x_cat_train = [
        combine_title_and_description(r["title"], r["description"]) for r in train_rows
    ]
    y_cat_train = [r["category"] for r in train_rows]
    x_cat_val = [
        combine_title_and_description(r["title"], r["description"]) for r in val_rows
    ]
    y_cat_val = [r["category"] for r in val_rows]

    cat_pipeline, cat_winner, cat_comparison = _train_and_select_model(
        x_train=x_cat_train,
        y_train=y_cat_train,
        x_val=x_cat_val,
        y_val=y_cat_val,
        task_label="CategoryClassifier",
    )

    x_prio_train = [
        build_priority_feature_text(
            title=r["title"], description=r["description"], facility_type=None
        )
        for r in train_rows
    ]
    y_prio_train = [r["priority"].lower() for r in train_rows]
    x_prio_val = [
        build_priority_feature_text(
            title=r["title"], description=r["description"], facility_type=None
        )
        for r in val_rows
    ]
    y_prio_val = [r["priority"].lower() for r in val_rows]

    prio_pipeline, prio_winner, prio_comparison = _train_and_select_model(
        x_train=x_prio_train,
        y_train=y_prio_train,
        x_val=x_prio_val,
        y_val=y_prio_val,
        task_label="PriorityPredictor",
    )

    # Fit multilingual TF-IDF duplicate fallback vectorizer strictly on training text
    dup_vectorizer = build_multilingual_tfidf_union(
        word_max_features=12000, char_max_features=18000, min_df_word=1, min_df_char=2
    )
    dup_vectorizer.fit(x_cat_train)

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(cat_pipeline, ARTIFACTS_DIR / "category_pipeline.joblib", compress=3)
    joblib.dump(prio_pipeline, ARTIFACTS_DIR / "priority_pipeline.joblib", compress=3)
    joblib.dump(dup_vectorizer, ARTIFACTS_DIR / "duplicate_vectorizer.joblib", compress=3)

    manifest = {
        "model_version": MODEL_VERSION,
        "dataset_version": DATASET_VERSION,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": RANDOM_SEED,
        "train_samples": len(train_rows),
        "val_samples": len(val_rows),
        "supported_categories": sorted({r["category"] for r in train_rows}),
        "category_model": {
            "selected_model_name": cat_winner,
            "calibration_note": (
                "LogisticRegression provides calibrated multinomial probabilities; "
                "LinearSVC uses sigmoid CalibratedClassifierCV calibration."
            ),
            "validation_comparison": cat_comparison,
        },
        "priority_model": {
            "selected_model_name": prio_winner,
            "validation_comparison": prio_comparison,
            "features_used": "complaint title + description + non-sensitive facility_type (zero student PII)",
        },
        "duplicate_detector": {
            "preferred_model": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            "fallback_engine": "tfidf_fallback",
            "fallback_features": "word (1,2) + char_wb (3,5) normalized TF-IDF cosine similarity",
        },
    }
    (ARTIFACTS_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    reset_ai_model_cache()
    print(f"Saved trained CPU artifacts to {ARTIFACTS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
