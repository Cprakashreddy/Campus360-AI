# Campus360 AI — Model Evaluation Report (`c360-sklearn-v1.0.0`)

> **Transparency Disclosure:** All offline evaluation figures below are generated strictly from scenario-disjoint **synthetic** evaluation data (`backend/ml/evaluation/metrics_report.json`). They represent reproducible synthetic benchmark measurements, not real-world institutional production accuracy.

## 1. Validation Comparison (`n = 540`)
| Task | Candidate Model | Val Accuracy | Val Macro F1 | Selected |
|---|---|---:|---:|:---:|
| Category | `LogisticRegression` | `0.6093` | `0.5976` | Yes |
| Category | `CalibratedLinearSVC` | `0.5944` | `0.5702` | — |
| Category | `MultinomialNB` | `0.5815` | `0.5715` | — |
| Priority | `CalibratedLinearSVC` | `0.7519` | `0.8034` | Yes |
| Priority | `LogisticRegression` | `0.7481` | `0.7983` | — |
| Priority | `MultinomialNB` | `0.7352` | `0.7853` | — |

*Hyperparameter experiment log (`backend/ml/evaluation/tuning_experiments.json`): evaluated `LR_C4_mindf1_char25` (`Val Macro F1 = 0.6098`) and alternative priority calibrations (`Val Macro F1 = 0.7963`); active production artifact bundle `c360-sklearn-v1.0.0` remained stable (`promoted_to_artifacts = false`).*

## 2. Three-Tier Classification Benchmark Summary
| Split | Samples | Category Acc | Category Macro F1 | Priority Acc | Priority Macro F1 |
|---|---:|---:|---:|---:|---:|
| Held-Out Synthetic Test (`test.csv`) | 552 | `0.6196` | `0.6158` | `0.6250` | `0.5626` |
| Independent Synthetic Eval (`independent_eval.csv`) | 240 | `0.8083` | `0.8073` | `0.6958` | `0.6756` |
| Locked Final Synthetic Eval (`locked_final_eval.csv`) | 72 | `0.8611` | `0.8567` | `0.6944` | `0.7024` |

### Selective Confidence Gating (`independent_eval.csv`, `n = 240`)
At `AI_CONFIDENCE_THRESHOLD = 0.55`, predictions meeting the threshold cover **`35.42%`** (`85/240`) of examples with **`100.0%` selective accuracy**, while flagging remaining **`64.58%`** (`155/240`) with `"Manual review recommended."`. Selective accuracy on a confident subset must never be reported as overall accuracy.

## 3. Duplicate Detection Engine Comparison (`duplicate_pairs_eval.csv`, `n = 160`)
| Engine & Threshold | Precision | Recall | F1 | Accuracy | CPU Query Latency |
|---|---:|---:|---:|---:|---|
| **Dense MiniLM (`0.60` tuned optimum)** | **`0.9375`** | **`0.9375`** | **`0.9375`** | **`0.9375`** | `p50=25.80ms`, `p95=39.56ms` |
| Dense MiniLM (`0.65`) | `0.9859` | `0.8750` | `0.9272` | `0.9313` | — |
| Dense MiniLM (`0.80` initial default) | `1.0000` | `0.2500` | `0.4000` | `0.6250` | — |
| **TF-IDF Fallback (`0.28` tuned fallback)** | `0.9636` | `0.6625` | `0.7852` | `0.8187` | `p50=2.378ms`, `p95=3.168ms` |

## 4. Measured Memory Trade-Off
- **Core Scikit-learn / TF-IDF Runtime RSS:** `163.86 MB`
- **With CPU PyTorch + `paraphrase-multilingual-MiniLM-L12-v2` Loaded:** `1,149.25 MB` (`+985.39 MB` delta, `1,878.27 ms` load time).
