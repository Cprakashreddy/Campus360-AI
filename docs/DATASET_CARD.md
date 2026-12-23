# Campus360 AI — Synthetic Dataset Card (`c360-synth-2026.1`)

## Overview
All datasets in `backend/ml/datasets/` are **100% synthetic** and created exclusively for CPU model development, scenario-disjoint testing, and multilingual robustness evaluation across Campus360 AI's 12 complaint categories. Zero real student names, roll numbers, contact details, or live institutional complaints appear in any file.

## Files & Sizes (`backend/scripts/generate_training_data.py`)
- `synthetic_complaints_full.csv` (`train.csv`, `val.csv`, `test.csv`): **3,844 labeled rows** split strictly by disjoint `scenario_group` identifiers so paraphrases from a scenario never span training and evaluation:
  - `train`: `2,752` rows
  - `val`: `540` rows
  - `test`: `552` rows
- `independent_eval.csv`: **240 independently authored rows** derived from fresh scenario phrasing outside the main training generator templates.
- `duplicate_pairs_eval.csv`: **160 curated pairs** (`80` semantic paraphrase duplicate pairs, `80` hard-negative distinct-issue pairs sharing facility keywords).

## Schema Columns
`complaint_id`, `title`, `description`, `category`, `priority`, `language`, `scenario_group`, `split`, `data_source`

## Language Coverage
- `en`: Standard & informal campus English (`"The classroom fan is not working."`)
- `te`: Native Telugu script (`"ల్యాబ్ లో వైఫై పనిచేయడం లేదు"`)
- `te_rom`: Romanized Telugu (`"Lab lo internet work avvatledu."`, `"Classroom lo projector display ravatledu."`)
- `mixed`: Code-mixed Telugu-English campus phrasing

## Priority Distribution Design
Priority labels (`LOW`, `MEDIUM`, `HIGH`, `CRITICAL`) vary realistically *within* each category (for example, routine `LOW` WiFi speed complaints vs `HIGH` exam-lab outages, or routine `MEDIUM` switch issues vs `CRITICAL` live-wire sparking) so the priority model cannot merely memorize category identity.

## Limitations
- Synthetic scenarios capture representative campus templates and noise variations, not the full vocabulary distribution, slang, or OCR/typos of a live student body over multiple semesters.
- Models trained on synthetic rows must be evaluated and recalibrated on consented anonymized institutional tickets before relying on confidence scores in production.
