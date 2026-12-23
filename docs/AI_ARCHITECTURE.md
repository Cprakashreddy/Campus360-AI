# Campus360 AI — Phase 6 AI Architecture

## Design Goals & Boundaries
- **100% Local CPU Inference:** Zero paid APIs, external translation services, or mandatory cloud LLMs. All inference runs in-process on CPU via Scikit-learn Joblib pipelines and deterministic rule engines.
- **Advisory Human-in-the-Loop Model:** ML outputs are strictly advisory. No model can automatically close, reject, or change complaint statuses, nor overwrite human decisions.
- **Safety-First Separation:** Deterministic keyword guardrails (`backend/app/ai/safety_rules.py`) run independently and enforce a minimum priority (`CRITICAL`/`HIGH`) and `is_sensitive` flag that ML cannot downgrade.
- **Fail-Safe Registration:** Post-submission triage runs via `analyze_complaint_safe()` *after* the complaint transaction commits. Missing artifacts or runtime errors degrade gracefully to `analysis_status="fallback"` / `"failed"` without blocking `POST /api/v1/student/complaints`.

## Package Layout (`backend/app/ai/`)
- `preprocessing.py`: NFKC normalization, ASCII lowercase (preserving Telugu Unicode `\u0c00-\u0c7f`), contraction expansion (retaining `"not"` and safety tokens), and `FeatureUnion` (`word (1,2)` + `char_wb (3,5)`).
- `safety_rules.py`: Authoritative English, Telugu script, and Romanized Telugu emergency/harassment rule evaluator + `merge_priority_with_safety()`.
- `model_registry.py`: Thread-safe lazy singleton loader (`get_ai_artifacts()`) validating safe paths inside `AI_ARTIFACTS_DIR`. Artifacts load once per worker process (no retraining at server startup).
- `classifier.py`: Calibrated 12-category prediction returning top prediction, calibrated confidence, and top-3 alternatives.
- `priority_predictor.py`: Priority classifier trained on complaint text + non-sensitive `facility_type` only (no student PII, no post-submission features), bounded by safety floor.
- `duplicate_detector.py`: Same-facility, non-sensitive, unresolved candidate filtering. Uses locally cached `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (`local_files_only=True`) when available, otherwise falls back cleanly to explicitly labeled `tfidf_fallback`.
- `summarizer.py`: Extractive verbatim sentence scoring prioritizing negations and safety signals without hallucinating causes or deadlines.
- `explainability.py`: Real per-feature attribution computed as `TF-IDF value * trained model linear weight` (handles `LogisticRegression`, `CalibratedClassifierCV`, and `MultinomialNB` log-prob contrast).
- `orchestrator.py`: Deterministic, bounded 10-node state machine returning structured `AIWorkflowResult` plus per-node timing telemetry (`execution_trace`):
  1. `input_validation`
  2. `text_preprocessing`
  3. `category_classification`
  4. `priority_prediction`
  5. `safety_rule_evaluation`
  6. `duplicate_detection`
  7. `department_recommendation`
  8. `complaint_summarization`
  9. `confidence_evaluation`
  10. `human_review_preparation`

## Database Separation (`0006_phase6`)
- `complaint_ai_analyses`: Stores predictions, confidence, safety JSON, explanation JSON, duplicate candidates, workflow trace, and review decision metadata (`human_reviewed`, `human_decision`).
- `complaint_duplicate_links`: Non-destructive directed relationship links (`confirmed`, `rejected`, `unlinked`) guarded against self-links, cycles, and sensitive complaints.
- `ai_review_feedback`: Stores Management overrides/approvals separately for offline audit and anonymized export (strictly excludes PII and sensitive cases).
