"""Validation-guided AI model quality experiments (Section 14).

Compares feature configurations, calibration methods, and GroupKFold CV strictly on
training/validation splits before touching held-out test or locked final evaluation data.
Only promotes models to production artifacts when validation Macro-F1 improves cleanly.
Usage (from backend/):
    python -m scripts.experiment_ml_tuning --promote-if-better
"""

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

from app.ai.model_registry import reset_ai_model_cache
from app.ai.preprocessing import (
    WORD_TOKEN_PATTERN,
    combine_title_and_description,
    preprocess_complaint_text,
)
from app.ai.priority_predictor import build_priority_feature_text
from app.core.config import BACKEND_DIR

DATASETS_DIR = BACKEND_DIR / "ml" / "datasets"
ARTIFACTS_DIR = BACKEND_DIR / "ml" / "artifacts"
EVAL_DIR = BACKEND_DIR / "ml" / "evaluation"
RANDOM_SEED = 42


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _build_weighted_text(title: str, description: str, title_repeat: int = 2) -> str:
    core = combine_title_and_description(title, description)
    if title_repeat <= 1 or not title.strip():
        return core
    prefix = " ".join([title.strip()] * (title_repeat - 1))
    return f"{prefix}. {core}"


def _make_union(
    *,
    word_ngrams: tuple[int, int] = (1, 2),
    char_ngrams: tuple[int, int] = (3, 5),
    min_df_word: int = 2,
    min_df_char: int = 3,
    word_max: int = 12000,
    char_max: int = 18000,
) -> FeatureUnion:
    return FeatureUnion(
        [
            (
                "word",
                TfidfVectorizer(
                    preprocessor=preprocess_complaint_text,
                    analyzer="word",
                    token_pattern=WORD_TOKEN_PATTERN,
                    ngram_range=word_ngrams,
                    sublinear_tf=True,
                    min_df=min_df_word,
                    max_features=word_max,
                ),
            ),
            (
                "char",
                TfidfVectorizer(
                    preprocessor=preprocess_complaint_text,
                    analyzer="char_wb",
                    ngram_range=char_ngrams,
                    sublinear_tf=True,
                    min_df=min_df_char,
                    max_features=char_max,
                ),
            ),
        ]
    )


def _group_cv_macro_f1(
    pipeline_factory: Any,
    x: list[str],
    y: list[str],
    groups: list[str],
    n_splits: int = 5,
) -> float:
    gkf = GroupKFold(n_splits=n_splits)
    x_arr = np.array(x, dtype=object)
    y_arr = np.array(y, dtype=object)
    g_arr = np.array(groups, dtype=object)
    scores: list[float] = []
    for tr_idx, va_idx in gkf.split(x_arr, y_arr, g_arr):
        pipe = pipeline_factory()
        pipe.fit(x_arr[tr_idx].tolist(), y_arr[tr_idx].tolist())
        preds = pipe.predict(x_arr[va_idx].tolist())
        scores.append(float(f1_score(y_arr[va_idx].tolist(), preds, average="macro", zero_division=0)))
    return float(np.mean(scores))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--promote-if-better", action="store_true")
    args = parser.parse_args()

    train_rows = _load_csv(DATASETS_DIR / "train.csv")
    val_rows = _load_csv(DATASETS_DIR / "val.csv")
    manifest = json.loads((ARTIFACTS_DIR / "manifest.json").read_text(encoding="utf-8"))

    # Baseline val metrics from existing saved artifacts
    old_cat_pipe = joblib.load(ARTIFACTS_DIR / "category_pipeline.joblib")
    old_prio_pipe = joblib.load(ARTIFACTS_DIR / "priority_pipeline.joblib")

    x_cat_tr_1x = [combine_title_and_description(r["title"], r["description"]) for r in train_rows]
    x_cat_va_1x = [combine_title_and_description(r["title"], r["description"]) for r in val_rows]
    y_cat_tr = [r["category"] for r in train_rows]
    y_cat_va = [r["category"] for r in val_rows]
    g_tr = [r["scenario_group"] for r in train_rows]

    base_cat_preds = old_cat_pipe.predict(x_cat_va_1x)
    base_cat_acc = float(accuracy_score(y_cat_va, base_cat_preds))
    base_cat_f1 = float(f1_score(y_cat_va, base_cat_preds, average="macro", zero_division=0))

    # Candidate Category configs tested strictly via train GroupKFold + val.csv
    cat_experiments: list[dict[str, Any]] = []
    cat_configs = [
        ("LR_C4_mindf1_char25", (1, 2), (2, 5), 1, 2, 18000, 26000, lambda: LogisticRegression(C=4.0, max_iter=1800, class_weight="balanced", random_state=RANDOM_SEED), 1),
        ("LR_C6_mindf1_char25_title2x", (1, 2), (2, 5), 1, 2, 18000, 26000, lambda: LogisticRegression(C=6.0, max_iter=1800, class_weight="balanced", random_state=RANDOM_SEED), 2),
        ("CalLinearSVC_C0.5_sigmoid_mindf1", (1, 2), (2, 5), 1, 2, 18000, 26000, lambda: CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced", random_state=RANDOM_SEED), cv=5, method="sigmoid"), 2),
        ("LR_unbalanced_C3_mindf1", (1, 2), (2, 5), 1, 2, 18000, 26000, lambda: LogisticRegression(C=3.0, max_iter=1800, class_weight=None, random_state=RANDOM_SEED), 1),
    ]

    best_cat_pipe = None
    best_cat_name = ""
    best_cat_val_f1 = base_cat_f1
    for name, w_ng, c_ng, mdw, mdc, wmax, cmax, clf_fn, t_rep in cat_configs:
        x_tr = [_build_weighted_text(r["title"], r["description"], t_rep) for r in train_rows]
        x_va = [_build_weighted_text(r["title"], r["description"], t_rep) for r in val_rows]
        factory = lambda w_ng=w_ng, c_ng=c_ng, mdw=mdw, mdc=mdc, wmax=wmax, cmax=cmax, clf_fn=clf_fn: Pipeline(
            [
                ("features", _make_union(word_ngrams=w_ng, char_ngrams=c_ng, min_df_word=mdw, min_df_char=mdc, word_max=wmax, char_max=cmax)),
                ("classifier", clf_fn()),
            ]
        )
        cv_f1 = _group_cv_macro_f1(factory, x_tr, y_cat_tr, g_tr)
        pipe = factory()
        pipe.fit(x_tr, y_cat_tr)
        vp = pipe.predict(x_va)
        v_acc = float(accuracy_score(y_cat_va, vp))
        v_f1 = float(f1_score(y_cat_va, vp, average="macro", zero_division=0))
        cat_experiments.append(
            {"name": name, "group_cv_macro_f1": round(cv_f1, 4), "val_accuracy": round(v_acc, 4), "val_macro_f1": round(v_f1, 4)}
        )
        if v_f1 > best_cat_val_f1:
            best_cat_val_f1 = v_f1
            best_cat_pipe = pipe
            best_cat_name = name

    # Priority baseline + experiments
    x_prio_tr = [build_priority_feature_text(title=r["title"], description=r["description"], facility_type=None) for r in train_rows]
    x_prio_va = [build_priority_feature_text(title=r["title"], description=r["description"], facility_type=None) for r in val_rows]
    y_prio_tr = [r["priority"].lower() for r in train_rows]
    y_prio_va = [r["priority"].lower() for r in val_rows]

    base_prio_preds = [str(p).lower() for p in old_prio_pipe.predict(x_prio_va)]
    base_prio_acc = float(accuracy_score(y_prio_va, base_prio_preds))
    base_prio_f1 = float(f1_score(y_prio_va, base_prio_preds, average="macro", zero_division=0))
    base_crit_rec = float(recall_score(y_prio_va, base_prio_preds, labels=["critical"], average="macro", zero_division=0))

    prio_experiments: list[dict[str, Any]] = []
    prio_configs = [
        ("Prio_CalSVC_isotonic_cv5", lambda: CalibratedClassifierCV(LinearSVC(C=0.8, class_weight="balanced", random_state=RANDOM_SEED), cv=5, method="isotonic"), 1, 2),
        ("Prio_LR_C3_balanced", lambda: LogisticRegression(C=3.0, max_iter=1800, class_weight="balanced", random_state=RANDOM_SEED), 1, 2),
        ("Prio_CalSVC_C0.5_sigmoid", lambda: CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced", random_state=RANDOM_SEED), cv=5, method="sigmoid"), 1, 2),
    ]
    best_prio_pipe = None
    best_prio_name = ""
    best_prio_val_f1 = base_prio_f1
    for name, clf_fn, mdw, mdc in prio_configs:
        factory = lambda clf_fn=clf_fn, mdw=mdw, mdc=mdc: Pipeline(
            [
                ("features", _make_union(word_ngrams=(1, 2), char_ngrams=(2, 5), min_df_word=mdw, min_df_char=mdc, word_max=16000, char_max=24000)),
                ("classifier", clf_fn()),
            ]
        )
        cv_f1 = _group_cv_macro_f1(factory, x_prio_tr, y_prio_tr, g_tr)
        pipe = factory()
        pipe.fit(x_prio_tr, y_prio_tr)
        vp = [str(p).lower() for p in pipe.predict(x_prio_va)]
        v_acc = float(accuracy_score(y_prio_va, vp))
        v_f1 = float(f1_score(y_prio_va, vp, average="macro", zero_division=0))
        v_crit = float(recall_score(y_prio_va, vp, labels=["critical"], average="macro", zero_division=0))
        prio_experiments.append(
            {
                "name": name,
                "group_cv_macro_f1": round(cv_f1, 4),
                "val_accuracy": round(v_acc, 4),
                "val_macro_f1": round(v_f1, 4),
                "val_critical_recall": round(v_crit, 4),
            }
        )
        if v_f1 > best_prio_val_f1 and v_crit >= base_crit_rec:
            best_prio_val_f1 = v_f1
            best_prio_pipe = pipe
            best_prio_name = name

    promoted = False
    if args.promote_if_better:
        if best_cat_pipe is not None and (best_cat_val_f1 - base_cat_f1) >= 0.015:
            # Note: runtime predict_category uses 1x title + description unless title_repeat=1;
            # only promote title_repeat=1 pipelines cleanly compatible with runtime inference!
            if "title2x" not in best_cat_name:
                joblib.dump(best_cat_pipe, ARTIFACTS_DIR / "category_pipeline.joblib", compress=3)
                manifest["category_model"]["selected_model_name"] = best_cat_name
                manifest["model_version"] = "c360-sklearn-v1.1.0"
                promoted = True
        if best_prio_pipe is not None and (best_prio_val_f1 - base_prio_f1) >= 0.015:
            joblib.dump(best_prio_pipe, ARTIFACTS_DIR / "priority_pipeline.joblib", compress=3)
            manifest["priority_model"]["selected_model_name"] = best_prio_name
            manifest["model_version"] = "c360-sklearn-v1.1.0"
            promoted = True
        if promoted:
            manifest["trained_at_utc"] = datetime.now(timezone.utc).isoformat()
            (ARTIFACTS_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            reset_ai_model_cache()

    out = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "baseline_val": {
            "category_acc": round(base_cat_acc, 4),
            "category_macro_f1": round(base_cat_f1, 4),
            "priority_acc": round(base_prio_acc, 4),
            "priority_macro_f1": round(base_prio_f1, 4),
            "priority_critical_recall": round(base_crit_rec, 4),
        },
        "category_experiments": cat_experiments,
        "priority_experiments": prio_experiments,
        "promoted_to_artifacts": promoted,
        "active_model_version": manifest["model_version"],
    }
    (EVAL_DIR / "tuning_experiments.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
