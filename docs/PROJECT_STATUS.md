# SRUJAN: Project Status

## 1. One-paragraph summary

SRUJAN is a Feedback Intelligence Platform built for the fictional food-delivery company QuickBite to support a live exhibition demo for judges, mentors, and product/operations teams. It collects customer feedback from two channels—batch CSV uploads (`official`) and employee-logged hallway or phone-call notes (`employee_reported`)—deduplicates and classifies each record offline, aggregates themes with daily trends, and offers per-customer AI summaries and follow-up chat. Its single most important idea is strict evidence grounding and trust separation: every insight and chat claim must link back to real `feedback_id` records, and `official` feedback is never mixed with unverified `employee_reported` notes.

---

## 2. What works today

| Feature | Status | Where it lives in the repo |
| --- | --- | --- |
| CSV import with row-level error report | Done | `backend/routers/import_csv.py`, `backend/pipeline/process.py` |
| Informal note capture (`employee_reported`, optional anonymous) | Done | `backend/routers/feedback.py` (`POST /feedback/informal`), `dashboard/poc_app.py` |
| SHA-256 deduplication (official vs. informal rules) | Done | `backend/pipeline/dedupe.py`, `backend/pipeline/process.py` |
| Offline analysis (category, sentiment, theme, confidence) | Done | `intelligence/analyze.py`, `intelligence/category_rules.py`, `intelligence/sentiment.py`, `intelligence/themes.py` |
| Themes with strong-signal rule (`>= 3` independent reporters & `>= 3` informal notes) and linked evidence | Done (API `summary` field is `None`; `summarize.py` exists standalone) | `backend/routers/themes.py`, `backend/services/theme_stats.py`, `intelligence/summarize.py`, `dashboard/poc_app.py` |
| Records explorer with filters and pagination | Done | `backend/routers/feedback.py` (`GET /feedback`), `dashboard/poc_app.py` |
| Customer insights (AI with rules-based fallback) | Done | `backend/routers/customers.py`, `backend/llm/insights.py`, `dashboard/components/customer_insights.py` |
| Customer follow-up chat (AI with `open` / `records_only` scope and fallback) | Done | `backend/routers/customers.py`, `backend/llm/chat.py`, `dashboard/components/customer_insights.py` |
| Demo reset (reloads `sample_data/demo_feedback.csv` in one transaction) | Done | `backend/routers/demo.py`, `dashboard/poc_app.py` |
| Streamlit dashboard (6 screens, dark theme, Altair charts) | Done | `dashboard/poc_app.py`, `dashboard/api_client.py`, `dashboard/theme.py`, `dashboard/components/customer_insights.py` |
| Custom HTML/CSS/JS frontend | Partial (exists only on `web` branch, not on `fix/issues` or `main`) | `web/` on branch `web` |

---

## 3. Architecture

```text
+-----------------------------------------------------------------------+
|  Capture & Dashboard (dashboard/poc_app.py, components/)              |
|  - Streamlit UI + Altair charts                                       |
|  - Talks ONLY via HTTP to dashboard/api_client.py                     |
+-----------------------------------+-----------------------------------+
                                    | HTTP / JSON
                                    v
+-----------------------------------------------------------------------+
|  FastAPI Backend (backend/main.py, backend/routers/)                  |
|  - /import/csv, /feedback/informal, /feedback, /themes, /demo/reset   |
|  - /customers, /customers/{customer}/insights, /customers/{customer}/chat
+-------------------+-------------------------------+-------------------+
                    |                               |
                    v                               v
+-----------------------------------+   +-------------------------------+
|  Pipeline (backend/pipeline/)     |   |  AI Layer (backend/llm/)      |
|  - Validate, parse dates, dedupe  |   |  - Gemini REST via urllib     |
|  - Calls intelligence/analyze.py  |   |  - Grounded on passed records |
+-------------------+---------------+   |  - Never touches SQLite       |
                    |                   +-------------------------------+
                    v
+-----------------------------------+
|  Intelligence (intelligence/)     |
|  - Pure offline analyze(text)     |
|  - Category rules, Taxonomy themes|
|  - Guarded ML + VADER sentiment   |
+-------------------+---------------+
                    |
                    v
+-----------------------------------+
|  SQLite Database (data/feedback.db|
|  via backend/database.py &        |
|  backend/models.py)               |
+-----------------------------------+
```

The Streamlit UI in `dashboard/poc_app.py` and `dashboard/components/customer_insights.py` never imports database or analysis code; it sends all requests through `dashboard/api_client.py` to the FastAPI server. FastAPI routers validate inputs with Pydantic (`backend/schemas.py`) and pass new feedback into `backend/pipeline/process.py`, which parses dates, checks for duplicates via `backend/pipeline/dedupe.py`, and calls `analyze()` in `intelligence/analyze.py`. The intelligence layer is a pure offline function (`text -> {category, sentiment, confidence, theme}`) with no database or network calls. Validated and classified records are stored in `data/feedback.db` using SQLAlchemy (`backend/models.py`). For customer insights and chat, `backend/routers/customers.py` queries matching records from SQLite and passes them as plain dictionaries to `backend/llm/insights.py` or `backend/llm/chat.py`, which call Gemini via `backend/llm/client.py` without ever touching the database.

Folder ownership (per `docs/PROJECT_BRIEF.md` and `AGENTS.md`):
- `backend/`: Member A (Backend and integration, lead)
- `intelligence/`: Member B (Analysis)
- `dashboard/`: Member C (Dashboard)
- `sample_data/`, `tests/`, `docs/`: Member D (Data, QA, docs)

---

## 4. API reference

All endpoints return JSON. Validation errors return HTTP `422` (`{"error": "Validation error", "details": [...]}`) and HTTP exceptions return `{"error": "...", "details": []}` (defined in `backend/main.py`).

| Method | Path | Purpose | Notable fields or error codes |
| --- | --- | --- | --- |
| `GET` | `/` | Health check | Returns `{"status": "ok"}` (`backend/main.py`). |
| `POST` | `/import/csv` | Batch upload UTF-8 `.csv` feedback | Limits: 5 MB, 5,000 rows, requires `text` column. Returns `{total, saved, duplicates, failed, errors: [{row, reason}]}`. `400` on invalid file. |
| `POST` | `/feedback/informal` | Save one `employee_reported` note | Body: `{text, created_at?, product_area?, customer?, anonymous, reporter?}`. `anonymous: true` sets `reporter_id="anonymous"`. Returns `409` (`{"error": "Duplicate feedback", "details": []}`) on same-reporter, same-text, same-day repeat. |
| `GET` | `/feedback` | List filtered, paginated feedback records | Query params: `source`, `category`, `sentiment`, `theme`, `trust_level`, `date_from` (`YYYY-MM-DD`), `date_to` (`YYYY-MM-DD`), `limit` (1–200, default 50), `offset` (`>= 0`). Returns `{total, items}`. `400` on invalid date/limit/offset. |
| `GET` | `/themes` | Aggregated theme stats and daily trends | Query param: `include_uncertain` (bool, default `false`). Returns list of `{theme, count, official_count, informal_count, independent_reporters, trend: [{date, count}], summary}`. |
| `GET` | `/themes/{theme}/records` | Newest-first records for one theme | Query params: `limit` (1–200, default 50), `offset` (`>= 0`). Returns `{theme, items}`. `404` if theme has no records; `400` on invalid limit/offset. |
| `POST` | `/demo/reset` | Replace DB rows with demo CSV in one transaction | Reads `sample_data/demo_feedback.csv` (or `DEMO_CSV_PATH`). Returns `{status: "ok", loaded}`. `400` if CSV missing/invalid; `500` on DB error. |
| `GET` | `/customers` | List distinct normalized customers | Normalizes by lowercasing and stripping spaces and dots. Returns `[{customer, record_count}]` sorted by count descending. |
| `GET` | `/customers/{customer}/insights` | Generate structured per-customer insights | Returns `status`: `"ok"` or `"insufficient_data"` (`< 2` records); `mode`: `"llm"`, `"fallback"`, or `"none"`; points carry validated `evidence` IDs. `502` on unhandled insight failure. |
| `POST` | `/customers/{customer}/chat` | Answer follow-up question for a customer | Body: `{question, history, insight?, scope?}` (`scope`: `"open"` or `"records_only"`). Returns `{status, mode, answer, answer_type, evidence}`. `status` can be `"ok"`, `"invalid"`, or `"insufficient_data"`. `500` on unhandled error. |

---

## 5. Intelligence layer

`intelligence/analyze.py` exposes `analyze(text)` (and `analyze_explained(text)`), combining three offline components:

- **Category (`intelligence/category_rules.py`)**: Uses compiled regex stem patterns for English/Hinglish keywords and substring matching for Devanagari across 6 categories (`bug`, `feature_request`, `complaint`, `suggestion`, `praise`, `question`). If the computed score falls below `CONFIDENCE_THRESHOLD = 0.4` (including any tie between top categories) or no keyword matches, it returns `"uncertain"`.
- **Theme (`intelligence/themes.py`)**: Loads `sample_data/taxonomy.json` (10 themes) at import time. Each matched keyword adds its word count to that theme's score (whole-word regex for Latin script, substring match for Devanagari). Highest score wins; ties or zero matches return `"uncertain"`.
- **Sentiment (`intelligence/sentiment.py`)**: Runs a three-stage pipeline:
  1. **Guard rules** return `"uncertain"` immediately for empty text, fewer than `3` words, `> 50%` Devanagari letters (`is_mostly_devanagari`), any of 11 Hinglish words (`nahi`, `hai`, `bahut`, `kya`, `accha`, `acha`, `kaam`, `raha`, `rahi`, `bekar`, `badhiya`), or any of 5 sarcasm markers (`yeah right`, `great, another`, `thanks for nothing`, `oh wonderful`, `just great`).
  2. **ML model**: Loads `intelligence/models/sentiment_tfidf_lr.joblib` (a scikit-learn `TfidfVectorizer(ngram_range=(1, 2), lowercase=True)` + `LogisticRegression(class_weight="balanced", max_iter=1000)` pipeline trained offline by `intelligence/train_sentiment.py`). If the top class probability is `>= 0.55` (`ML_CONFIDENCE_THRESHOLD`), that label is returned.
  3. **VADER fallback**: If the ML model is missing, errors, or has probability `< 0.55`, VADER (`SentimentIntensityAnalyzer` extended with a domain lexicon of food-delivery/app terms and 29 multi-word `_NEGATIVE_PHRASES`) scores the text (`>= 0.35` positive, `<= -0.35` negative, otherwise neutral; negative phrase with compound `< 0.35` forces `negative`).
- **Confidence**: Computed in `intelligence/category_rules.py` (`_compute_confidence()`) as a **rule score**, not a calibrated probability: `0.35 * min(winning_score / 3.0, 1.0) + 0.65 * ((winning_score - runner_up_score) / winning_score)`. It is rounded to 2 decimal places (and capped at `0.5` for mostly-Devanagari text without keyword matches).
- **Speed per record**: Contract 2 requires `< 200 ms` per record, and `tests/test_sentiment_ml.py` (`test_analyze_contract_and_latency_preserved`) verifies `analyze()` finishes in `< 200.0 ms` after model warm-up. Exact benchmark milliseconds per row: Not verified (no benchmark output is stored in the repository).

---

## 6. AI layer (Gemini)

- **Provider**: Google Gemini REST API (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`) called via Python's built-in `urllib.request` in `backend/llm/client.py` (no extra SDK dependency).
- **Environment variables** (read directly via `os.getenv` in `backend/llm/client.py`):
  - `GEMINI_API_KEY` (required for live AI calls)
  - `LLM_ENABLED` (default `"true"`; `"false"`, `"0"`, `"no"`, `"off"` disable LLM calls)
  - `LLM_MODEL` (default `"gemini-3.5-flash-lite"`)
  - `LLM_FALLBACK_MODEL` (optional secondary model name)
  - `LLM_TIMEOUT` (default `"30"` seconds)
- **Retries and fallback**: Busy or temporary HTTP status codes `{429, 500, 502, 503, 504}` are retried up to 2 times per model with delays of `1.0s` and `3.0s`. If the primary model fails, `LLM_FALLBACK_MODEL` (if set) is tried with the same retry schedule.
- **Grounding**: The LLM never touches the database. `backend/routers/customers.py` queries records and passes them as JSON inside `<records>...</records>` (and optional sanitized `<insight>...</insight>` in chat). `insights.py` filters out any point whose `evidence` list contains no valid `feedback_id` from the customer's records (`rejected_points` counts removed items). `chat.py` caps prompts to the 50 most recent records, last 6 history messages, and 500-character questions, and strips any invalid `feedback_id` from `evidence`.
- **Chat answer types and scopes**: `POST /customers/{customer}/chat` accepts `scope` `"open"` (default) or `"records_only"`, and returns `answer_type` as `"records"`, `"general"`, or `"mixed"`. In `"records_only"` scope, general-knowledge answers are replaced with `"I can only answer from this customer's feedback."`. In `"records"` mode, if the model provides no valid `evidence` IDs and does not clearly state the info is missing, the answer is replaced with `"I could not find support for that in the records."`.
- **When the model is unavailable**:
  - `build_insight()` returns `status: "ok"`, `mode: "fallback"` with a rules-based summary (`N records, M negative. Themes: ...`) and empty point lists.
  - `answer_question()` returns `status: "ok"`, `mode: "fallback"` with `"AI is unavailable right now, so I cannot answer. The records for this customer are listed in the table."` and the truncated error reason in `note`.

---

## 7. Data

All data in `sample_data/` is synthetic, created for the fictional food-delivery company **QuickBite**:

- `sample_data/demo_feedback.csv` (413 data rows): Synthetic exhibition dataset with columns `text,created_at,source,customer,product_area,source_record_id,trust_level,reporter`.
- `sample_data/labelled.csv` (100 data rows): In-sample labelled training/dev set (`text,true_category,true_sentiment,true_theme,language`) with 65 negative, 21 neutral, and 14 positive rows across English, Hinglish, Hindi, and Marathi.
- `sample_data/labelled_holdout.csv` (61 data rows): Held-out draft evaluation set (`text,true_category,true_sentiment,true_theme,language,reviewed`), disjoint from `demo_feedback.csv` and `labelled.csv`.
- `sample_data/messy_import_test.csv` (11 data rows): Edge-case CSV (`text,created_at,source,customer,product_area,source_record_id`) for testing import validation, blanks, and date formats.
- `sample_data/taxonomy.json`: Defines 10 themes (`payment_failure`, `late_delivery`, `app_performance`, `refund_delay`, `coupon_offers`, `food_quality`, `order_accuracy`, `delivery_partner`, `app_features`, `customer_support`) and `"uncertain"` fallback.

---

## 8. Testing and quality

Test files in `tests/`:
- `tests/test_chat.py`: Customer chat grounding, `open` vs `records_only` scope, evidence ID filtering, input caps, fallback on `LLMUnavailable`/bad JSON, and `POST /customers/{customer}/chat` API behavior.
- `tests/test_customer_insights.py`: Customer name normalization (`_normalize_customer`), record shape, and `GET /customers/{customer}/insights` route behavior.
- `tests/test_customer_insights_api.py`: `GET /customers` listing/sorting and `GET /customers/{customer}/insights` API responses.
- `tests/test_holdout.py`: Verifies `sample_data/labelled_holdout.csv` has `>= 50` rows and zero text overlap with `demo_feedback.csv` and `labelled.csv`.
- `tests/test_llm_insights.py`: `build_insight()` minimum record threshold (`< 2`), JSON parsing, evidence ID validation, and rules-based fallback.
- `tests/test_process_dates.py`: Date parsing rules, CSV row validation, and deduplication.
- `tests/test_sentiment_ml.py`: `sentiment_tfidf_lr.joblib` loading, probability validity, guard rules, VADER fallback on missing/corrupted/low-confidence model, and `< 200 ms` `analyze()` latency.
- `tests/test_text_groups_and_split.py` (untracked in working tree on `fix/issues`): Tests `core_text()` template grouping, `split_holdout()`, and `check_no_holdout_overlap()`.

Pytest run on this branch (`.\.venv\Scripts\python.exe -m pytest tests -q`):
- **68 passed, 0 failed, 0 expected-fail** (11.50s).

Date-handling rule (`backend/pipeline/process.py` `parse_created_at()`):
- ISO `YYYY-MM-DD` and ISO datetimes are parsed as ISO.
- Slash, dash, and dot dates (`DD/MM/YYYY`, `DD-MM-YYYY`, `DD.MM.YYYY`) are parsed **day-first** into UTC midnight.
- Blank dates default to `import_time`. Unrecognized dates (such as month-first `04/13/2026`) fail the row with `"date not recognised (use YYYY-MM-DD or DD/MM/YYYY)"`.

---

## 9. Measured accuracy, stated honestly

- Held-out draft check (61 rows, labels NOT yet reviewed at the time): theme 31%, category 36%, sentiment 37% strict accuracy. Sentiment benchmark: full system 37.3% (95% CI 25 to 49%), majority-class baseline 50.8%, VADER only 49.2%, raw ML model only 54.2%.
- Earlier 100% theme and 87% category figures were measured on the same file the rules and model were developed on and are IN-SAMPLE; they are not a claim of real-world accuracy.
- The system answers "uncertain" on purpose when no rule fires or the text is Hindi, Hinglish or has sarcasm markers.
- Latest locked test-set result: [LEAD TO FILL IN AFTER THE SINGLE TEST RUN]

All data is synthetic and the figures are not real-world accuracy.

---

## 10. Known limitations

- **Operational complaints without emotional words**: Sentiment accuracy is weak (37.3% strict on the 61-row draft holdout) when feedback states a factual problem without strong sentiment words or uses unfamiliar phrasing.
- **No Hindi or Hinglish sentiment support**: `intelligence/sentiment.py` explicitly returns `"uncertain"` for mostly-Devanagari text and 11 Hinglish words rather than classifying them.
- **Sarcasm not handled**: Only 5 fixed sarcasm phrases trigger `"uncertain"`; general sarcasm is misclassified.
- **Confidence is a rule score, not a calibrated probability**: `confidence` in `analyze()` comes from category keyword-count and margin rules (`intelligence/category_rules.py`), not from a calibrated probability across category, sentiment, and theme.
- **Small, imbalanced training set**: `sample_data/labelled.csv` has only 100 rows (65 negative, 21 neutral, 14 positive) across 4 languages.
- **Free-tier LLM latency and rate limits**: Gemini calls can hit `429`/5xx errors (retried with 1s/3s backoff) and add network latency (`dashboard/api_client.py` uses a 40s timeout for insight/chat calls).
- **Customer insight minimum**: `backend/llm/insights.py` requires `MIN_RECORDS = 2` for a customer before generating insights.
- **Theme summary not wired**: `backend/services/theme_stats.py` returns `"summary": None` for every theme; `intelligence/summarize.py` is not yet connected to `GET /themes`.
- **`analysis_version` is static**: `backend/pipeline/process.py` writes `ANALYSIS_VERSION = "rules-v1"` to every record even though sentiment uses the TF-IDF + Logistic Regression model.

---

## 11. Branches and merge status

| Branch | Purpose (from commits/files) | Merged into `main`? |
| --- | --- | --- |
| `main` | Integration base branch | Base |
| `fix/issues` (current) | Pytest config (`pytest.ini`), plus local uncommitted work on grouped CV, `benchmark.py`, `split_holdout.py`, `text_groups.py` | Not merged |
| `web` | Custom HTML/CSS/JS frontend (`web/`, `docs/DESIGN_PLAN.md`) | Not merged |
| `ml` | TF-IDF + Logistic Regression sentiment model and UI polish | Merged (PR #12) |
| `style` | Streamlit UI enhancements and customer insights dashboard | Merged (PR #11) |
| `chat` / `chat2` | Customer chat endpoint and UI (`chat2` tip: Not verified beyond branch list) | `chat` commits appear in `main` history; branch refs remain unmerged |
| `llm` | Gemini LLM client and customer insights | Branch ref unmerged (insights/client commits merged via PRs) |
| `backend` | Early backend router/pipeline work | Not merged (older branch) |
| `test` | Test suite updates | Merged into `main` (`32260b9`) |
| `fix/taxonomy-name` | Taxonomy key compatibility fix | Not merged |
| `fix/gitignore-pycache` | Stop tracking `__pycache__` | Merged (PR #6) |
| `fix/requirements-vader` | Add `vaderSentiment`, `streamlit`, and helpers to `requirements.txt` | Merged (PR #7) |
| `origin/part-d` | Part D QA tests, demo script, pitch docs, open questions (`3f67703`) | Not merged |
| `origin/dashboard` | Early Streamlit dashboard branch | Not merged |
| `origin/intelligence-layer` | Early intelligence module branch | Not merged |

---

## 12. Roadmap

- **In progress** (uncommitted in working tree on `fix/issues`):
  - Template-group deduplication (`intelligence/text_groups.py`) and `StratifiedGroupKFold` 5-fold CV in `intelligence/train_sentiment.py` to prevent template leakage.
  - Holdout splitter (`intelligence/split_holdout.py`) to create `labelled_dev.csv` and a locked `labelled_test.csv` once all holdout rows are reviewed.
  - Sentiment benchmarking script (`intelligence/benchmark.py`) comparing full system, VADER-only, ML-only, and majority-class baseline.
- **Planned**:
  - Merge `web` branch hand-built HTML/CSS/JS frontend (`web/`) to replace the temporary Streamlit UI.
  - Improve sentiment accuracy with more varied training data and calibrated confidence.
  - Complete the single locked test-set evaluation run after holdout review.
- **Ideas**:
  - Wire `intelligence/summarize.py` into `GET /themes` (currently `summary` is `None`).
  - Spike detection on daily theme trends.
  - Useful-vs-vague feedback quality signal.

---

## 13. How to run

Run from the repository root (`d:\SRUJAN`) in Windows PowerShell:

1. **Create and activate virtual environment, install dependencies**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. **Optional environment variables** (set in the terminal running `uvicorn` for AI insights/chat; skip for offline-only mode):
   - `GEMINI_API_KEY`
   - `LLM_ENABLED` (default `"true"`)
   - `LLM_MODEL` (default `"gemini-3.5-flash-lite"`)
   - `LLM_FALLBACK_MODEL` (optional)
   - `LLM_TIMEOUT` (default `"30"`)
   - `DEMO_CSV_PATH` (optional override for `/demo/reset`)
   - `API_URL` (optional for dashboard, default `"http://127.0.0.1:8000"`)
3. **Start the FastAPI backend** (Terminal 1; creates `data/feedback.db` automatically):
   ```powershell
   python -m uvicorn backend.main:app --reload
   ```
4. **Start the Streamlit dashboard** (Terminal 2, with `.venv` activated):
   ```powershell
   python -m streamlit run dashboard\poc_app.py
   ```
   Open `http://localhost:8501` and use **Reset demo data** in the sidebar to load `sample_data/demo_feedback.csv`.
5. **Run the offline test suite**:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest tests -q
   ```

---

## 14. Team and roles

- **Member A (`[name]`) — Backend & integration (lead)**: Owns `backend/`. FastAPI app, SQLite/SQLAlchemy models, ingestion pipeline, deduplication, API routers, and Gemini LLM client/grounding.
- **Member B (`[name]`) — Analysis**: Owns `intelligence/`. Pure offline `analyze(text)` contract, category rules, taxonomy theme matching, sentiment pipeline (guard rules, TF-IDF + LR model, VADER fallback), and evaluation/training scripts.
- **Member C (`[name]`) — Dashboard**: Owns `dashboard/`. Streamlit UI, Altair charts, dark theme styling, `api_client.py`, and Customer Insights/Chat components.
- **Member D (`[name]`) — Data, QA, docs**: Owns `sample_data/`, `tests/`, and `docs/`. Synthetic datasets, taxonomy, pytest suite, and project documentation.

---

## 15. Safety and trust rules

- **Trust levels are never mixed**: Official CSV uploads (`official`, unless overridden in CSV) and employee notes (`employee_reported`) are tracked separately across the database, `/themes` counts, and UI badges.
- **Every insight cites evidence**: Customer insights filter out any point lacking a valid `feedback_id`, and customer chat validates `evidence` IDs against the customer's records.
- **No invented quotes**: Prompts and `intelligence/summarize.py` restrict summaries strictly to linked record text.
- **Advisory suggestions**: All suggested actions in customer insights and `summarize.py` are explicitly labelled as advisory and requiring human review.
- **Failed CSV rows are never silently dropped**: `POST /import/csv` reports exact row numbers and failure reasons in `errors`.
