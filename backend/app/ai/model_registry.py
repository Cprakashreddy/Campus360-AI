"""Thread-safe lazy singleton loader for trusted local ML Joblib artifacts."""

from dataclasses import dataclass
import json
from pathlib import Path
from threading import Lock
from typing import Any

import joblib

from app.core.config import Settings

_TRUSTED_FILENAMES: dict[str, str] = {
    "category": "category_pipeline.joblib",
    "priority": "priority_pipeline.joblib",
    "duplicate_tfidf": "duplicate_vectorizer.joblib",
    "manifest": "manifest.json",
}


@dataclass(frozen=True)
class LoadedAIArtifacts:
    """In-memory handle for loaded CPU inference pipelines and metadata."""

    artifacts_dir: Path
    manifest: dict[str, Any]
    category_pipeline: Any | None
    priority_pipeline: Any | None
    duplicate_vectorizer: Any | None
    category_ready: bool
    priority_ready: bool
    duplicate_tfidf_ready: bool
    load_errors: tuple[str, ...]

    @property
    def model_version(self) -> str:
        return str(self.manifest.get("model_version") or "untrained-fallback")


_registry_lock = Lock()
_cached_key: str | None = None
_cached_bundle: LoadedAIArtifacts | None = None


def _safe_artifact_path(base_dir: Path, filename: str) -> Path:
    resolved_base = base_dir.resolve()
    candidate = (resolved_base / filename).resolve()
    if not candidate.is_relative_to(resolved_base):
        raise ValueError("Untrusted artifact path rejected.")
    return candidate


def _load_from_directory(artifacts_dir: Path) -> LoadedAIArtifacts:
    resolved_dir = artifacts_dir.resolve()
    errors: list[str] = []
    manifest: dict[str, Any] = {}

    if not resolved_dir.is_dir():
        return LoadedAIArtifacts(
            artifacts_dir=resolved_dir,
            manifest={},
            category_pipeline=None,
            priority_pipeline=None,
            duplicate_vectorizer=None,
            category_ready=False,
            priority_ready=False,
            duplicate_tfidf_ready=False,
            load_errors=("Trained ML artifact directory has not been initialized yet.",),
        )

    try:
        manifest_path = _safe_artifact_path(resolved_dir, _TRUSTED_FILENAMES["manifest"])
        if manifest_path.is_file():
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        errors.append(f"Manifest read warning: {exc}")

    cat_model = None
    prio_model = None
    dup_vec = None

    for key, attr_label in (
        ("category", "category classifier"),
        ("priority", "priority classifier"),
        ("duplicate_tfidf", "TF-IDF duplicate vectorizer"),
    ):
        try:
            path = _safe_artifact_path(resolved_dir, _TRUSTED_FILENAMES[key])
            if not path.is_file():
                errors.append(f"Missing trained artifact for {attr_label}.")
                continue
            loaded = joblib.load(path)
            if key == "category":
                cat_model = loaded
            elif key == "priority":
                prio_model = loaded
            else:
                dup_vec = loaded
        except Exception as exc:
            errors.append(f"Failed loading {attr_label}: {exc}")

    return LoadedAIArtifacts(
        artifacts_dir=resolved_dir,
        manifest=manifest,
        category_pipeline=cat_model,
        priority_pipeline=prio_model,
        duplicate_vectorizer=dup_vec,
        category_ready=cat_model is not None,
        priority_ready=prio_model is not None,
        duplicate_tfidf_ready=dup_vec is not None,
        load_errors=tuple(errors),
    )


def get_ai_artifacts(settings: Settings) -> LoadedAIArtifacts:
    """Lazy-load and cache local Joblib models once per worker process."""
    global _cached_key, _cached_bundle
    target_dir = settings.ai_artifacts_path
    key = str(target_dir)

    with _registry_lock:
        if _cached_bundle is not None and _cached_key == key:
            return _cached_bundle
        bundle = _load_from_directory(target_dir)
        _cached_key = key
        _cached_bundle = bundle
        return bundle


def reset_ai_model_cache() -> None:
    """Clear cached models cleanly (for model promotion or unit tests)."""
    global _cached_key, _cached_bundle
    with _registry_lock:
        _cached_key = None
        _cached_bundle = None
