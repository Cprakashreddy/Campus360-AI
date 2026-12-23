"""Evaluate saved AI models on held-out test, independent eval, untouched locked eval, duplicates, and CPU/RAM cost.

Usage (from backend/):
    python -m scripts.evaluate_models
"""

import csv
import ctypes
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any

import joblib
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)
from sklearn.metrics.pairwise import cosine_similarity

from app.ai.preprocessing import combine_title_and_description
from app.ai.priority_predictor import build_priority_feature_text
from app.core.config import BACKEND_DIR, Settings

DATASETS_DIR = BACKEND_DIR / "ml" / "datasets"
ARTIFACTS_DIR = BACKEND_DIR / "ml" / "artifacts"
EVAL_DIR = BACKEND_DIR / "ml" / "evaluation"


def _get_rss_mb() -> float | None:
    try:
        import ctypes.wintypes as wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.c_ulong),
                ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        get_proc = ctypes.windll.kernel32.GetCurrentProcess  # type: ignore[attr-defined]
        get_proc.restype = wintypes.HANDLE
        get_mem = ctypes.windll.psapi.GetProcessMemoryInfo  # type: ignore[attr-defined]
        get_mem.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD]
        get_mem.restype = wintypes.BOOL

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(counters)
        h_proc = get_proc()
        if get_mem(h_proc, ctypes.byref(counters), counters.cb):
            return round(counters.WorkingSetSize / (1024 * 1024), 2)
    except Exception:
        pass
    return None


def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _evaluate_classifier(
    pipeline: Any,
    x_data: list[str],
    y_true: list[str],
    labels: list[str],
) -> dict[str, Any]:
    preds = [str(p) for p in pipeline.predict(x_data)]
    probs = pipeline.predict_proba(x_data)
    confidences = [float(np.max(row)) for row in probs]

    acc = float(accuracy_score(y_true, preds))
    macro_p, macro_r, macro_f1, _ = precision_recall_fscore_support(
        y_true, preds, labels=labels, average="macro", zero_division=0
    )
    report = classification_report(
        y_true, preds, labels=labels, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(y_true, preds, labels=labels).tolist()

    per_class = {
        lbl: {
            "precision": round(float(report[lbl]["precision"]), 4),
            "recall": round(float(report[lbl]["recall"]), 4),
            "f1": round(float(report[lbl]["f1-score"]), 4),
            "support": int(report[lbl]["support"]),
        }
        for lbl in labels
        if lbl in report
    }

    return {
        "samples": len(y_true),
        "accuracy": round(acc, 4),
        "macro_precision": round(float(macro_p), 4),
        "macro_recall": round(float(macro_r), 4),
        "macro_f1": round(float(macro_f1), 4),
        "mean_confidence": round(float(np.mean(confidences)), 4),
        "labels": labels,
        "per_class": per_class,
        "confusion_matrix": cm,
    }


def _evaluate_languages(
    pipeline: Any,
    rows: list[dict[str, str]],
) -> dict[str, dict[str, Any]]:
    by_lang: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_lang.setdefault(row["language"], []).append(row)

    results: dict[str, dict[str, Any]] = {}
    for lang, items in sorted(by_lang.items()):
        x_lang = [combine_title_and_description(r["title"], r["description"]) for r in items]
        y_lang = [r["category"] for r in items]
        preds = [str(p) for p in pipeline.predict(x_lang)]
        _, _, macro_f1, _ = precision_recall_fscore_support(
            y_lang, preds, average="macro", zero_division=0
        )
        results[lang] = {
            "samples": len(items),
            "accuracy": round(float(accuracy_score(y_lang, preds)), 4),
            "macro_f1": round(float(macro_f1), 4),
        }
    return results


def _sweep_thresholds(
    y_true: list[int],
    sims: list[float],
    thresholds: list[float],
) -> tuple[list[dict[str, Any]], float]:
    sweep: list[dict[str, Any]] = []
    best_thresh = thresholds[0]
    best_f1 = -1.0
    for thresh in thresholds:
        preds = [1 if s >= thresh else 0 for s in sims]
        p, r, f1, _ = precision_recall_fscore_support(
            y_true, preds, pos_label=1, average="binary", zero_division=0
        )
        acc = float(accuracy_score(y_true, preds))
        entry = {
            "threshold": thresh,
            "precision": round(float(p), 4),
            "recall": round(float(r), 4),
            "f1": round(float(f1), 4),
            "accuracy": round(acc, 4),
        }
        sweep.append(entry)
        if float(f1) > best_f1:
            best_f1 = float(f1)
            best_thresh = thresh
    return sweep, best_thresh


def _evaluate_duplicates(dup_vec: Any, pair_rows: list[dict[str, str]]) -> dict[str, Any]:
    y_true = [int(r["is_duplicate"]) for r in pair_rows]
    texts_a = [r["text_a"] for r in pair_rows]
    texts_b = [r["text_b"] for r in pair_rows]

    t_tf_start = time.perf_counter()
    mat_a = dup_vec.transform(texts_a)
    mat_b = dup_vec.transform(texts_b)
    tfidf_sims = [
        float(cosine_similarity(mat_a[i : i + 1], mat_b[i : i + 1])[0][0])
        for i in range(len(pair_rows))
    ]
    tfidf_batch_ms = round((time.perf_counter() - t_tf_start) * 1000.0, 2)
    tfidf_sweep, best_tfidf_thresh = _sweep_thresholds(
        y_true, tfidf_sims, [0.20, 0.25, 0.28, 0.32, 0.36, 0.40, 0.50, 0.65, 0.80]
    )

    dense_benchmark: dict[str, Any] = {"available": False}
    rss_before = _get_rss_mb()
    try:
        from sentence_transformers import SentenceTransformer

        settings = Settings()
        t_load = time.perf_counter()
        st_model = SentenceTransformer(
            settings.AI_EMBEDDING_MODEL_NAME,
            device="cpu",
            local_files_only=True,
        )
        load_ms = round((time.perf_counter() - t_load) * 1000.0, 2)
        rss_after = _get_rss_mb()

        t_enc = time.perf_counter()
        emb_a = st_model.encode(texts_a, normalize_embeddings=True, show_progress_bar=False)
        emb_b = st_model.encode(texts_b, normalize_embeddings=True, show_progress_bar=False)
        dense_batch_ms = round((time.perf_counter() - t_enc) * 1000.0, 2)
        dense_sims = [float(np.dot(emb_a[i], emb_b[i])) for i in range(len(pair_rows))]

        # Measure single-pair/query CPU latency across first 30 examples
        single_times: list[float] = []
        pool_embs = emb_b[:10]
        for txt in texts_a[:30]:
            ts = time.perf_counter()
            q = st_model.encode([txt], normalize_embeddings=True, show_progress_bar=False)
            _ = q @ pool_embs.T
            single_times.append((time.perf_counter() - ts) * 1000.0)

        dense_sweep, best_dense_thresh = _sweep_thresholds(
            y_true, dense_sims, [0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85]
        )
        dense_benchmark = {
            "available": True,
            "model_name": settings.AI_EMBEDDING_MODEL_NAME,
            "license": "Apache-2.0",
            "model_load_ms": load_ms,
            "batch_160_pairs_ms": dense_batch_ms,
            "single_query_p50_ms": round(float(np.percentile(single_times, 50)), 2),
            "single_query_p95_ms": round(float(np.percentile(single_times, 95)), 2),
            "rss_before_mb": rss_before,
            "rss_after_mb": rss_after,
            "rss_delta_mb": round(rss_after - rss_before, 2) if (rss_after and rss_before) else None,
            "recommended_dense_threshold": best_dense_thresh,
            "threshold_sweep": dense_sweep,
        }
    except Exception as exc:
        dense_benchmark = {"available": False, "reason": str(exc)[:200]}

    return {
        "engine_evaluated": (
            "sentence_transformers (with tfidf_fallback benchmark)"
            if dense_benchmark.get("available")
            else "tfidf_fallback"
        ),
        "total_pairs": len(pair_rows),
        "positive_pairs": sum(y_true),
        "negative_pairs": len(y_true) - sum(y_true),
        "initial_experimental_threshold": 0.80,
        "recommended_fallback_threshold": best_tfidf_thresh,
        "tfidf_batch_160_pairs_ms": tfidf_batch_ms,
        "threshold_sweep": (
            dense_benchmark["threshold_sweep"]
            if dense_benchmark.get("available")
            else tfidf_sweep
        ),
        "tfidf_fallback_sweep": tfidf_sweep,
        "dense_sentence_transformer_eval": dense_benchmark,
    }


def _evaluate_confidence_thresholds(pipeline: Any, x_data: list[str], y_true: list[str]) -> list[dict[str, Any]]:
    probs = pipeline.predict_proba(x_data)
    classes = [str(c) for c in pipeline.classes_]
    top_idx = np.argmax(probs, axis=1)
    confs = np.max(probs, axis=1)
    preds = [classes[i] for i in top_idx]

    rows: list[dict[str, Any]] = []
    for t in (0.45, 0.55, 0.65, 0.75):
        accepted = [i for i, c in enumerate(confs) if c >= t]
        cov = len(accepted) / len(x_data) if x_data else 0.0
        sel_acc = (
            sum(1 for i in accepted if preds[i] == y_true[i]) / len(accepted)
            if accepted
            else 0.0
        )
        rows.append(
            {
                "threshold": t,
                "coverage": round(cov, 4),
                "selective_accuracy": round(sel_acc, 4),
                "flagged_for_manual_review": len(x_data) - len(accepted),
            }
        )
    return rows


def _measure_cpu_latency(cat_pipeline: Any, prio_pipeline: Any, dup_vec: Any, samples: list[str]) -> dict[str, float]:
    subset = samples[:80]
    cat_times: list[float] = []
    prio_times: list[float] = []
    dup_times: list[float] = []

    ref_pool = dup_vec.transform(subset[:10])
    for txt in subset:
        t0 = time.perf_counter()
        cat_pipeline.predict_proba([txt])
        cat_times.append((time.perf_counter() - t0) * 1000.0)

        t1 = time.perf_counter()
        prio_pipeline.predict_proba([txt])
        prio_times.append((time.perf_counter() - t1) * 1000.0)

        t2 = time.perf_counter()
        q = dup_vec.transform([txt])
        cosine_similarity(q, ref_pool)
        dup_times.append((time.perf_counter() - t2) * 1000.0)

    return {
        "samples_timed": len(subset),
        "category_p50_ms": round(float(np.percentile(cat_times, 50)), 3),
        "category_p95_ms": round(float(np.percentile(cat_times, 95)), 3),
        "priority_p50_ms": round(float(np.percentile(prio_times, 50)), 3),
        "priority_p95_ms": round(float(np.percentile(prio_times, 95)), 3),
        "duplicate_tfidf_p50_ms": round(float(np.percentile(dup_times, 50)), 3),
        "duplicate_tfidf_p95_ms": round(float(np.percentile(dup_times, 95)), 3),
    }


def main() -> int:
    manifest = json.loads((ARTIFACTS_DIR / "manifest.json").read_text(encoding="utf-8"))
    cat_pipeline = joblib.load(ARTIFACTS_DIR / "category_pipeline.joblib")
    prio_pipeline = joblib.load(ARTIFACTS_DIR / "priority_pipeline.joblib")
    dup_vec = joblib.load(ARTIFACTS_DIR / "duplicate_vectorizer.joblib")

    test_rows = _load_csv(DATASETS_DIR / "test.csv")
    ind_rows = _load_csv(DATASETS_DIR / "independent_eval.csv")
    pair_rows = _load_csv(DATASETS_DIR / "duplicate_pairs_eval.csv")
    locked_path = DATASETS_DIR / "locked_final_eval.csv"
    locked_rows = _load_csv(locked_path) if locked_path.is_file() else []

    cat_labels = [str(c) for c in manifest["supported_categories"]]
    prio_labels = ["low", "medium", "high", "critical"]

    x_cat_test = [combine_title_and_description(r["title"], r["description"]) for r in test_rows]
    y_cat_test = [r["category"] for r in test_rows]
    x_cat_ind = [combine_title_and_description(r["title"], r["description"]) for r in ind_rows]
    y_cat_ind = [r["category"] for r in ind_rows]

    x_prio_test = [build_priority_feature_text(title=r["title"], description=r["description"], facility_type=None) for r in test_rows]
    y_prio_test = [r["priority"].lower() for r in test_rows]
    x_prio_ind = [build_priority_feature_text(title=r["title"], description=r["description"], facility_type=None) for r in ind_rows]
    y_prio_ind = [r["priority"].lower() for r in ind_rows]

    report: dict[str, Any] = {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation_disclaimer": (
            "All metrics below were measured on held-out synthetic scenario splits, "
            "independently authored synthetic scenarios, and the untouched locked evaluation set. "
            "Real-world college complaint accuracy must be validated on genuine campus tickets after deployment."
        ),
        "model_version": manifest["model_version"],
        "dataset_version": manifest["dataset_version"],
        "dataset_sizes": {
            "train": manifest["train_samples"],
            "validation": manifest["val_samples"],
            "held_out_test": len(test_rows),
            "independent_eval": len(ind_rows),
            "locked_final_eval": len(locked_rows),
            "duplicate_pairs": len(pair_rows),
        },
        "model_comparison_validation": {
            "category": manifest["category_model"]["validation_comparison"],
            "category_selected": manifest["category_model"]["selected_model_name"],
            "priority": manifest["priority_model"]["validation_comparison"],
            "priority_selected": manifest["priority_model"]["selected_model_name"],
        },
        "category_held_out_test": _evaluate_classifier(cat_pipeline, x_cat_test, y_cat_test, cat_labels),
        "category_independent_eval": _evaluate_classifier(cat_pipeline, x_cat_ind, y_cat_ind, cat_labels),
        "category_language_breakdown_test": _evaluate_languages(cat_pipeline, test_rows),
        "category_language_breakdown_independent": _evaluate_languages(cat_pipeline, ind_rows),
        "priority_held_out_test": _evaluate_classifier(prio_pipeline, x_prio_test, y_prio_test, prio_labels),
        "priority_independent_eval": _evaluate_classifier(prio_pipeline, x_prio_ind, y_prio_ind, prio_labels),
        "confidence_threshold_analysis_independent": _evaluate_confidence_thresholds(cat_pipeline, x_cat_ind, y_cat_ind),
        "duplicate_detection_eval": _evaluate_duplicates(dup_vec, pair_rows),
        "cpu_latency_benchmark": _measure_cpu_latency(cat_pipeline, prio_pipeline, dup_vec, x_cat_ind),
    }

    if locked_rows:
        x_cat_lock = [combine_title_and_description(r["title"], r["description"]) for r in locked_rows]
        y_cat_lock = [r["category"] for r in locked_rows]
        x_prio_lock = [build_priority_feature_text(title=r["title"], description=r["description"], facility_type=None) for r in locked_rows]
        y_prio_lock = [r["priority"].lower() for r in locked_rows]
        report["category_locked_final_eval"] = _evaluate_classifier(cat_pipeline, x_cat_lock, y_cat_lock, cat_labels)
        report["priority_locked_final_eval"] = _evaluate_classifier(prio_pipeline, x_prio_lock, y_prio_lock, prio_labels)
        report["category_language_breakdown_locked_final"] = _evaluate_languages(cat_pipeline, locked_rows)

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVAL_DIR / "metrics_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print("Evaluation Report Saved ->", out_path)
    print(f"Category Test Acc={report['category_held_out_test']['accuracy']} MacroF1={report['category_held_out_test']['macro_f1']}")
    print(f"Category Independent Acc={report['category_independent_eval']['accuracy']} MacroF1={report['category_independent_eval']['macro_f1']}")
    if locked_rows:
        print(f"Category Locked Final Acc={report['category_locked_final_eval']['accuracy']} MacroF1={report['category_locked_final_eval']['macro_f1']}")
        print(f"Priority Locked Final Acc={report['priority_locked_final_eval']['accuracy']} MacroF1={report['priority_locked_final_eval']['macro_f1']}")
    print("Dense ST Eval:", report["duplicate_detection_eval"]["dense_sentence_transformer_eval"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
