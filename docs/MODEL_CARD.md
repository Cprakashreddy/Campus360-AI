# Campus360 AI — Model Card (`c360-sklearn-v1.0.0`)

## 1. Runtime AI Model Inventory
| Component | Algorithm / Weights | Footprint / Latency (Measured) | License |
|---|---|---|---|
| Category Classifier | `FeatureUnion(word 1–2, char_wb 3–5 TF-IDF)` + `LogisticRegression` | `p50 = 1.931 ms`, `p95 = 2.592 ms` | BSD-3-Clause |
| Priority Classifier | `FeatureUnion(word 1–2, char_wb 3–5 TF-IDF)` + `CalibratedClassifierCV(LinearSVC)` | `p50 = 4.178 ms`, `p95 = 5.310 ms` | BSD-3-Clause |
| Semantic Duplicate Engine (Primary) | Cached `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384-dim, CPU `local_files_only=True`) | Load `1,878.27 ms`, `p50 = 25.80 ms`, `p95 = 39.56 ms`, RSS `+985.39 MB` | Apache-2.0 |
| Duplicate Similarity Fallback | Local multilingual word + `char_wb` TF-IDF cosine (`duplicate_vectorizer.joblib`) | `p50 = 2.378 ms`, `p95 = 3.168 ms`, ~164 MB baseline RSS | BSD-3-Clause |
| Safety Rules Engine | Deterministic English + Telugu + Romanized Telugu hazard/harassment rules | `< 1 ms` | MIT (Project) |

## 2. Intended Use & Constraints
- Advisory category autocomplete (`POST /api/v1/student/ai/suggest-category`) and Management triage suggestions (`/management/complaints/[ref]`).
- **Human-in-the-Loop Policy:** ML models never automatically close, reject, or change ticket states, nor suppress deterministic safety/harassment escalations.
- Predictions below `AI_CONFIDENCE_THRESHOLD` (`0.55`) display `"Manual review recommended."`.

## 3. Threshold Calibration (`AI_DUPLICATE_SIMILARITY_THRESHOLD = 0.60`)
Benchmark sweeps on `160` multilingual pairs demonstrated that an initial threshold of `0.80` yielded only `0.25` recall (`F1 = 0.4000`) on paraphrased pairs with `MiniLM-L12-v2`. Tuning `AI_DUPLICATE_SIMILARITY_THRESHOLD` to `0.60` achieved balanced `0.9375` precision, `0.9375` recall, and `0.9375` F1, while constrained deployments without PyTorch/CPU embeddings retain explicit `tfidf_fallback` (`0.28`, `F1 = 0.7852`).

## 4. Offline Retraining & Packaging Options
- Minimal lightweight deployment: `backend/requirements.txt` (~164 MB RSS, uses TF-IDF fallback duplicate engine).
- Full multilingual semantic duplicate deployment: add `backend/requirements-optional-ai.txt` (`torch` CPU + `sentence-transformers`).
- Offline script flow: `generate_training_data.py` -> `train_models.py` -> `generate_locked_eval.py` -> `evaluate_models.py`.
