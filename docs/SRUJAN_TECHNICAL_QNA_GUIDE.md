# SRUJAN – Complete Technical Architecture, Codebase Walkthrough & Q&A Guide

> **Purpose:** Study guide and technical reference for the **SRUJAN – Feedback Intelligence Platform** (branch `chat`), verified directly against the repository source code.

---

## PART 1 – Project Architecture

### 1.1 What Problem Does SRUJAN Solve?
Organizations receive customer feedback across **formal channels** (CSV exports from support tickets, app reviews, surveys) and **informal channels** (hallway conversations, phone calls, or chats reported by employees). Informal notes are often lost or mixed uncritically with verified data. SRUJAN collects both in one place, **clearly separates trust levels** (`official` vs `employee_reported`), **automatically classifies** every note offline, **groups feedback into themes** with daily trends, and **generates evidence-linked customer insights and follow-up chat** without ever inventing quotes.

### 1.2 Main Features
1. **Overview Dashboard**: Live counts (`Total`, `Official`, `Employee-reported`, `Themes`), top theme, strong-signal themes, bar/trend charts, and a *"How SRUJAN analyses sentiment"* transparency expander.
2. **Informal Feedback Capture (`Add feedback`)**: Employees submit hallway/call notes with optional customer, product area, and anonymous mode.
3. **Batch CSV Import (`Upload CSV`)**: Uploads UTF-8 `.csv` files (up to 5 MB / 5,000 rows), validates every row, deduplicates, and reports exact per-row errors.
4. **Themes & Evidence (`Themes and evidence`)**: Aggregates themes, highlights **strong signals** ($\ge 3$ independent employee reporters and $\ge 3$ informal notes), renders sparklines and trend charts, and links every theme to its raw records.
5. **Filterable Records Explorer (`Records`)**: Filters by source, category, sentiment, trust level, theme, and UTC date range with pagination (50 per page).
6. **Customer Insights & Follow-Up Chat (`Customer insights`)**: Per-customer AI summary (Gemini via `urllib`, with rules-based fallback) and a multi-turn follow-up chat (`open` or `records_only` scope) with `#feedback_id` evidence tags.
7. **Demo Reset**: One-click reset to `sample_data/demo_feedback.csv` in a single database transaction.

### 1.3 Why Each Technology Is Used
- **Streamlit (`dashboard/poc_app.py`)**: Rapidly builds an interactive multi-page analytics UI in pure Python without writing separate HTML/JS/React.
- **FastAPI (`backend/main.py`)**: Modern, fast Python web framework that validates requests with Pydantic, generates OpenAPI docs, and separates business/DB logic from the UI.
- **SQLite + SQLAlchemy (`backend/database.py`, `backend/models.py`)**: Zero-setup file-based relational database (`data/feedback.db`) accessed cleanly through Python classes (ORM) instead of raw SQL strings.
- **Scikit-learn + VADER (`intelligence/sentiment.py`, `intelligence/train_sentiment.py`)**: Lightweight offline NLP combining a trained **TF-IDF + Logistic Regression** model with **VADER** and rule-based guards so classification runs locally in milliseconds.
- **Gemini REST API via `urllib` (`backend/llm/client.py`)**: Optional cloud LLM integration for customer insights and follow-up chat, with automatic rules-based fallback when offline or unconfigured.

### 1.4 System Layers Explained
- **Frontend (`dashboard/`)**: What the user sees and clicks in the browser (Streamlit). It never touches SQLite or `intelligence/` directly.
- **API Client (`dashboard/api_client.py`)**: The single bridge in `dashboard/` that sends HTTP requests (`requests`) to FastAPI and returns `(ok, data_or_error)`.
- **Backend (`backend/`)**: The FastAPI server that validates HTTP requests, runs the ingestion/deduplication pipeline, talks to the database, and optionally calls Gemini.
- **Database (`data/feedback.db`)**: Persistent SQLite file storing the `feedback` table.
- **Intelligence Layer (`intelligence/`)**: Pure offline Python functions (`analyze(text)`) that classify text into `category`, `sentiment`, `confidence`, and `theme`.

### 1.5 Architecture Diagram

```mermaid
flowchart LR
    User["User (Browser)"] --> UI["Streamlit Dashboard<br/>(dashboard/poc_app.py,<br/>customer_insights.py)"]
    UI --> Client["API Client<br/>(dashboard/api_client.py)"]
    Client -->|"HTTP / JSON<br/>(127.0.0.1:8000)"| API["FastAPI Backend<br/>(backend/main.py & routers/)"]

    API -->|"Write / Ingest"| Pipe["Pipeline<br/>(backend/pipeline/process.py,<br/>dedupe.py)"]
    Pipe -->|"analyze(text)"| Intel["Intelligence Layer<br/>(intelligence/analyze.py)"]
    Intel --> ML["ML Sentiment Model<br/>(sentiment_tfidf_lr.joblib)<br/>+ VADER Fallback"]
    Pipe -->|"SQLAlchemy ORM"| DB[("SQLite Database<br/>data/feedback.db")]

    API -->|"Read / Filter / Aggregate"| DB
    API -.->|"Optional Online LLM<br/>(urllib + GEMINI_API_KEY)"| Gemini["Google Gemini API<br/>(backend/llm/client.py)"]
    API -->|"Fallback if offline"| Rules["Rules-based Fallback<br/>(insights.py / chat.py)"]
```
*(Solid arrows = core offline path; dashed arrow = optional online Gemini integration.)*

---

## PART 2 – Complete Folder-by-Folder Explanation

| Folder | Responsibility | Key Files |
| --- | --- | --- |
| `backend/` | FastAPI server, DB, pipeline, LLM orchestration | `main.py`, `database.py`, `models.py`, `schemas.py`, `routers/*`, `pipeline/*`, `services/*`, `llm/*` |
| `intelligence/` | Pure offline NLP classification & ML training | `analyze.py`, `sentiment.py`, `category_rules.py`, `themes.py`, `text_utils.py`, `summarize.py`, `train_sentiment.py`, `evaluate.py`, `models/` |
| `dashboard/` | Streamlit UI, theme CSS, HTTP API client | `poc_app.py`, `api_client.py`, `theme.py`, `components/customer_insights.py` |
| `tests/` | Automated `pytest` unit & integration tests | `test_chat.py`, `test_customer_insights.py`, `test_customer_insights_api.py`, `test_llm_insights.py`, `test_sentiment_ml.py` |
| `sample_data/` | Taxonomy, demo CSV, messy test CSV, labelled dataset | `taxonomy.json`, `demo_feedback.csv`, `messy_import_test.csv`, `labelled.csv` |
| `docs/` | Project brief, pitch/prompts, this Q&A guide | `PROJECT_BRIEF.md`, `SRUJAN_TECHNICAL_QNA_GUIDE.md` |
| `data/` | Runtime SQLite database folder | `feedback.db` |

### A. `backend/` Deep Dive
- **`backend/main.py`**: Creates `app = FastAPI(title="Srujan", lifespan=lifespan)`, calls `init_db()` on startup, registers `RequestValidationError` (422) and `StarletteHTTPException` handlers returning Contract 3's `{"error": "...", "details": []}` shape, includes all 5 routers (`feedback`, `import_csv`, `themes`, `demo`, `customers`), and exposes `GET /`.
- **`backend/database.py`**: Resolves `DB_PATH = PROJECT_ROOT / "data" / "feedback.db"`, builds `engine` with `check_same_thread=False`, defines `SessionLocal`, `Base`, `init_db()`, and the FastAPI dependency `get_db()`.
- **`backend/models.py`**: Defines the `Feedback` SQLAlchemy model mapped to table `"feedback"` (Contract 1).
- **`backend/schemas.py`**: Pydantic models for request validation (`InformalFeedbackRequest`) and JSON responses (`FeedbackResponse`, `CsvImportResponse`, `ThemeStatsResponse`, `ThemeRecordsResponse`, `DemoResetResponse`, etc.).
- **`backend/pipeline/dedupe.py`**: `make_dedupe_key()` builds a SHA-256 hash:
  - If `source == "informal"`: `sha256("informal|<reporter_id>|<lowercased trimmed text>|<YYYY-MM-DD>")` (so the same person repeating the same note on the same day is a duplicate, while different reporters are not).
  - Otherwise: `sha256("<source>|<source_record_id>")` if `source_record_id` is present, else `sha256("<lowercased trimmed text>|<YYYY-MM-DD>|<source>")`.
- **`backend/pipeline/process.py`**:
  - `process_and_save_feedback()`: Trims inputs, normalizes `created_at` to UTC, computes `dedupe_key`, checks if `dedupe_key` already exists, calls `_safe_analyze(clean_text)` (wraps `intelligence.analyze.analyze()` with Contract 1 validation and `"uncertain"` fallback), inserts `Feedback` row with `ANALYSIS_VERSION = "rules-v1"`, and catches `IntegrityError` as duplicate.
  - `process_csv_row()`: Validates CSV row (`text`, `source` defaulting to `"csv_upload"`, `trust_level` defaulting to `"official"`, `reporter` $\le 100$ chars, `created_at` defaulting to `import_time`) and delegates to `process_and_save_feedback()`.
- **`backend/routers/`**:
  - `feedback.py`: `POST /feedback/informal` (returns 409 on duplicate) and `GET /feedback` (filtered via `build_feedback_query()`, newest-first, `limit` 1–200, `offset` $\ge 0$).
  - `import_csv.py`: `POST /import/csv` (checks `.csv` extension, $\le 5\text{ MB}$, non-empty, UTF-8/BOM decoding, `text` column present, $\le 5000$ rows, processes row-by-row and collects per-row errors).
  - `themes.py` + `services/theme_stats.py`: `GET /themes` and `GET /themes/{theme}/records` (aggregates `count`, `official_count`, `informal_count`, `independent_reporters`, and sorted `trend` `[{"date", "count"}]`).
  - `demo.py`: `POST /demo/reset` (deletes all `Feedback` rows and loads `sample_data/demo_feedback.csv` inside a single atomic transaction).
  - `customers.py`: `GET /customers` (normalizes names via `_normalize_customer()` = strip, lowercase, remove spaces and dots), `GET /customers/{customer}/insights`, and `POST /customers/{customer}/chat`.
- **`backend/llm/`**:
  - `client.py`: `generate(system, prompt, max_tokens=2048)` calls Google Gemini via `urllib.request.urlopen` using `GEMINI_API_KEY` and `LLM_MODEL` (with retry on busy errors and optional fallback model). Raises `LLMUnavailable` if disabled (`LLM_ENABLED=false`), unconfigured, unreachable, or invalid.
  - `insights.py`: `build_insight(customer, records)` requires `MIN_RECORDS = 2`, sends `<records>` JSON to Gemini, strips code fences, filters out any points without valid `feedback_id`s, and falls back to `_fallback_summary()` on `LLMUnavailable` or bad JSON.
  - `chat.py`: `answer_question(customer, records, history, question, insight=None, scope="open")` caps to 50 recent records, 6 history messages, and 500-char questions; sanitizes `<insight>` (300-char string cap, 3000-char total cap); validates `answer_type` (`"records"`, `"general"`, `"mixed"`) and `evidence` IDs; and returns `"fallback"` with a 200-char `"note"` on errors.

### B. `intelligence/` Deep Dive
- **`intelligence/text_utils.py`**: `normalize(text)` (strip + lowercase) and `is_mostly_devanagari(text)` ($> 50\%$ Devanagari letters `\u0900`–`\u097f`).
- **`intelligence/category_rules.py`**: `classify_category(text)` matches compiled regexes for `bug`, `feature_request`, `complaint`, `suggestion`, `praise`, `question` across English, Hinglish, and Devanagari, computing `confidence = 0.35 * score_strength + 0.65 * margin_ratio`. Below `CONFIDENCE_THRESHOLD = 0.4` returns `"uncertain"`.
- **`intelligence/themes.py`**: `_load_taxonomy()` reads `sample_data/taxonomy.json` once at import. `get_theme(text)` scores themes by matched keyword word counts; ties or zero matches return `"uncertain"`.
- **`intelligence/analyze.py`**:
  - `analyze_explained(text)` calls `classify_category`, `get_sentiment`, and `get_theme`.
  - `analyze(text)` returns strictly the 4 Contract 2 keys: `{"category", "sentiment", "confidence", "theme"}`.
- **`intelligence/summarize.py`**: `summarize_theme(records)` builds a purely offline, verbatim-cited plain-text summary (with `#id` citations and advisory action).
- **`intelligence/evaluate.py`**: Offline accuracy evaluation script that runs `analyze()` over `sample_data/labelled.csv` and prints accuracy/per-class metrics.

#### ML Sentiment Model Explained (All 20 Key Questions)
1. **Training dataset**: `sample_data/labelled.csv` (100 rows, 0 nulls, 0 duplicates).
2. **Storage**: `sample_data/labelled.csv`.
3. **Columns**: `text`, `true_category`, `true_sentiment`, `true_theme`, `language` (note: `language` is **not** used as a model feature).
4. **Sentiment labels**: Lowercase `"negative"` (65), `"neutral"` (21), `"positive"` (14).
5. **TF-IDF (Term Frequency – Inverse Document Frequency)**: Converts text into numbers by giving higher weight to words that appear frequently in a feedback note but rarely across all notes (down-weighting common filler words like `"the"`, `"is"`).
6. **Unigrams and bigrams (`ngram_range=(1, 2)`)**: Unigrams are single words (`"late"`, `"cold"`), while bigrams are 2-word pairs (`"not working"`, `"very late"`, `"charged twice"`), capturing negation and short phrases.
7. **Logistic Regression**: A fast, interpretable linear classifier that learns a weight for each word/bigram and outputs class probabilities via softmax.
8. **Why `class_weight="balanced"`**: Because 65% of rows are `negative` and only 14% are `positive`, `"balanced"` automatically up-weights minority classes (`positive`, `neutral`) during training so the model doesn't ignore them.
9. **Stratified 5-fold cross-validation (`StratifiedKFold`)**: Splits the 100 rows into 5 folds while keeping the same 65/21/14 class ratio in every fold, generating **out-of-fold** predictions (`cross_val_predict`) so no record is ever evaluated by a model that trained on it.
10. **Metrics**:
    - **Accuracy** (`0.8500` vs `0.6500` DummyClassifier): Overall % of correct predictions.
    - **Precision** (Macro `0.8289`): Out of all records predicted as class X, how many truly were X.
    - **Recall** (Macro `0.8026`): Out of all true class X records, how many did the model catch.
    - **F1-score** (Macro `0.8141` vs `0.2626` DummyClassifier): Harmonic mean of precision and recall.
11. **Confusion matrix** (rows = true, cols = pred, `['negative', 'neutral', 'positive']`):
    `[[59, 3, 3], [6, 15, 0], [3, 0, 11]]` — shows `negative` is strongest (59/65) and `neutral` has 6 rows confused as `negative`.
12. **Saved model path**: `intelligence/models/sentiment_tfidf_lr.joblib` (contains a `scikit-learn` `Pipeline` with `"tfidf"` and `"clf"`).
13. **Loading**: `_get_ml_model()` in `intelligence/sentiment.py` resolves `_MODEL_PATH` relative to `__file__`, calls `joblib.load(_MODEL_PATH)` once, and caches it in `_ML_MODEL` (`_ML_MODEL_LOADED = True`).
14. **Inference path**: `get_sentiment(text)` runs guard rules first, then passes `text.strip()` to `_predict_ml(text.strip())`.
15. **`predict_proba()`**: `model.predict_proba([text])[0]` returns `[p_negative, p_neutral, p_positive]` summing to `1.0`; `_predict_ml` picks `best_idx = max(...)`, maps `model.classes_[best_idx]`, and takes `confidence = float(probs[best_idx])`.
16. **Confidence threshold `0.55`**: `ML_CONFIDENCE_THRESHOLD = 0.55` in `intelligence/sentiment.py` requires the top class probability to be at least 55% before trusting the ML prediction.
17. **Below `0.55`**: `_predict_ml()` returns `None`, and `get_sentiment()` falls back to VADER + `_NEGATIVE_PHRASES`.
18. **Missing or corrupted model**: `_get_ml_model()` catches exceptions and returns `None`; `_predict_ml()` catches `predict_proba` exceptions and returns `None` — both trigger VADER fallback seamlessly.
19. **VADER fallback**: Uses `_ANALYZER.polarity_scores(text.strip())["compound"]` (with `_DOMAIN_LEXICON` updates), checks `_NEGATIVE_PHRASES` when `compound < 0.35`, and thresholds at `>= 0.35` (`positive`), `<= -0.35` (`negative`), else `neutral`.
20. **Early `"uncertain"` guards**: Empty text, `< 3` words (`MIN_WORDS = 3`), $> 50\%$ Devanagari (`is_mostly_devanagari`), Hinglish words (`_HINGLISH_PATTERNS`), and sarcasm markers (`_SARCASM_MARKERS`) return `"uncertain"` **before** ML/VADER because TF-IDF (mostly English) and VADER (English lexicon) cannot reliably score those inputs.
- **Training vs Inference**: `train_sentiment.py` runs **offline once** to fit and save `.joblib`; `sentiment.py` only **loads** the `.joblib` file for fast ($< 200\text{ ms}$) inference.
- **Dataset limitations**: Only 100 rows, imbalanced (65/21/14), and 4 languages (`en`: 65, `hi_en`: 24, `hi`: 9, `mr`: 2) — minority folds have only 2–3 test examples, and `labelled.csv` is also used by `evaluate.py`.

### C. `dashboard/` Deep Dive
- **`dashboard/poc_app.py`**: Streamlit entry point (`main()`), sets page config, calls `apply_theme()`, checks API health (`api_client.check_health()`), renders sidebar (`render_sidebar()`), and dispatches to `render_overview()`, `render_add_feedback()`, `render_upload_csv()`, `render_themes_and_evidence()`, `render_records()`, and `render_customer_insights()`.
- **`dashboard/api_client.py`**: Only file in `dashboard/` that imports `requests`. Every function calls `_request()` (with 10s default timeout, 40s for LLM endpoints) and returns `(True, json_data)` or `(False, friendly_error)`.
- **`dashboard/theme.py`**: Centralized dark navy/teal/violet CSS (`apply_theme()`), rounded cards/inputs/containers, `html_block()`, `callout_html()`, `badge_html()`, `evidence_tags_html()`, `sparkline_svg()`, `split_bar_html()`, `records_column_config()`, and `style_records_dataframe()`.
- **`dashboard/components/customer_insights.py`**: Customer selector, `Generate insight` button, insight cards with `#ID` evidence pills, `Supporting records` expander, and the `"Ask about this customer"` multi-turn chat panel (`st.session_state["customer_chats"]`, `scope` toggle, 5 chips, `Clear chat`).

### D. `tests/` Deep Dive
- **Unit tests** test isolated functions (e.g., `answer_question`, `build_insight`, `get_sentiment` with mocks). **Integration tests** test end-to-end flows across FastAPI routers + SQLite or `analyze()`.
- **`pytest`** discovers and runs all `test_*.py` files (currently **53 passing tests**):
  - `test_chat.py` (20 tests): Prompt constraints, `evidence` validation, `answer_type`, `scope="records_only"`, `<insight>` sanitization, fallback notes, customer matching.
  - `test_customer_insights.py` (4 tests) & `test_customer_insights_api.py` (6 tests): Customer grouping, route registration, 1-record/unknown-customer handling, DB evidence integrity.
  - `test_llm_insights.py` (5 tests): `MIN_RECORDS`, JSON parsing, fake ID rejection, `LLMUnavailable` fallback, `employee_reported` normalization.
  - `test_sentiment_ml.py` (18 tests): Artifact loading, probabilities, determinism, ML positive/negative/neutral predictions, `< 0.55` VADER fallback, missing/corrupted/exception/invalid-label fallbacks, caching, guard rules, and `< 200 ms` latency.

### E. `sample_data/` and `docs/`
- `sample_data/taxonomy.json`: Theme definitions, keywords, and `product_area` mappings.
- `sample_data/demo_feedback.csv` (413 rows): Synthetic **demo data** loaded by `POST /demo/reset`.
- `sample_data/labelled.csv` (100 rows): Ground-truth **training/evaluation data** (`true_category`, `true_sentiment`, `true_theme`, `language`).
- `sample_data/messy_import_test.csv` (11 rows): **Test data** with blank text and duplicates to verify CSV error reporting.
- **Real user feedback**: Notes submitted via `Add feedback` or `Upload CSV` stored in `data/feedback.db`.
- `docs/PROJECT_BRIEF.md`: Team ownership, stack rules, and Contracts 1–3.

---

## PART 3 – Complete Data Flow

### Flow 1: Adding Feedback Manually
1. User fills `Add feedback` form in `dashboard/poc_app.py` (`render_add_feedback()`) and clicks **Submit feedback**.
2. `poc_app.py` calls `api_client.submit_informal(text, product_area, customer, reporter, anonymous)` (`dashboard/api_client.py`).
3. `api_client.py` sends `POST http://127.0.0.1:8000/feedback/informal` with JSON body.
4. FastAPI validates the body against `InformalFeedbackRequest` (`backend/schemas.py`) and routes to `create_informal_feedback()` (`backend/routers/feedback.py`).
5. `create_informal_feedback()` sets `source="informal"`, `trust_level="employee_reported"`, `reporter_id="anonymous"` (if anonymous), and calls `process_and_save_feedback()` (`backend/pipeline/process.py`).
6. `process_and_save_feedback()` trims text, computes SHA-256 `dedupe_key` (`make_dedupe_key()`), and checks SQLite for duplicates (returns `409 Conflict` if duplicate).
7. Calls `_safe_analyze(clean_text)` $\rightarrow$ `intelligence.analyze.analyze(clean_text)` $\rightarrow$ `classify_category()`, `get_sentiment()` (guards $\rightarrow$ ML $\rightarrow$ VADER fallback), `get_theme()`.
8. Inserts a `Feedback` row into `data/feedback.db` and commits.
9. FastAPI serializes the row via `FeedbackResponse` and returns `200 OK` JSON.
10. Streamlit stores it in `st.session_state["last_informal_result"]`, reruns, and displays the saved card with trust badge, category, sentiment, theme, and confidence bar.

### Flow 2: Uploading a CSV
1. User selects a `.csv` in `st.file_uploader` (`render_upload_csv()`, `dashboard/poc_app.py`) and clicks **Import**.
2. `api_client.import_csv(name, bytes)` sends `POST /import/csv` as `multipart/form-data`.
3. `import_csv()` (`backend/routers/import_csv.py`) validates `.csv` extension, $\le 5\text{ MB}$, non-empty, UTF-8/BOM decoding, `text` column present, and $\le 5000$ rows.
4. Loops over rows (starting at spreadsheet row 2), calling `process_csv_row()` (`backend/pipeline/process.py`): cleans fields, validates `trust_level`, parses `created_at`, computes `dedupe_key`, runs `_safe_analyze()`, and commits valid rows.
5. Invalid rows raise `ValueError`, roll back only that row, increment `failed`, and append `{"row": row_num, "reason": ...}` to `errors`.
6. Returns `CsvImportResponse` (`{"total", "saved", "duplicates", "failed", "errors"}`), which Streamlit renders as 4 metric callout cards + an error table if `errors` is non-empty.

### Flow 3: ML Sentiment Classification (Step-by-Step Example)
Trace sentence: **`"Delivery was very late and food arrived cold"`**
1. Enters `process_and_save_feedback()` $\rightarrow$ `_safe_analyze()` $\rightarrow$ `analyze()` $\rightarrow$ `get_sentiment(text)` (`intelligence/sentiment.py`).
2. **Guard rules**: Non-empty $\checkmark$, $\ge 3$ words (8 words) $\checkmark$, not Devanagari $\checkmark$, no Hinglish words $\checkmark$, no sarcasm markers $\checkmark$.
3. **ML model loading**: `_get_ml_model()` loads `intelligence/models/sentiment_tfidf_lr.joblib` once and caches it in `_ML_MODEL`.
4. **TF-IDF + Logistic Regression**: `_predict_ml()` calls `model.predict_proba([text])[0]`. TF-IDF vectorizes unigrams (`"late"`, `"cold"`) and bigrams (`"very late"`, `"arrived cold"`); Logistic Regression computes `[p_neg, p_neu, p_pos]`.
5. **Threshold check (`0.55`)**: If max probability $\ge 0.55$, returns `(label, "ML TF-IDF+LR (...)")`. For this specific sentence on the 100-row model, max probability is `0.471` (`< 0.55`), so `_predict_ml()` returns `None`.
6. **VADER fallback**: `get_sentiment()` runs `_ANALYZER.polarity_scores(text)["compound"]` (with `_DOMAIN_LEXICON` where `"late": -1.8`, `"cold": -1.8`). Since `compound <= -0.35`, it returns `("negative", "VADER compound=... (<= -0.35)")`.
7. `analyze()` returns `{"category": "complaint", "sentiment": "negative", "confidence": ..., "theme": "delivery_partner"}`, which `process_and_save_feedback()` saves to SQLite.

### Flow 4: Generating Customer Insights & Follow-Up Chat
1. User opens **Customer insights** (`dashboard/components/customer_insights.py`), which calls `GET /customers` to populate the dropdown.
2. Clicking **Generate insight** calls `api_client.get_customer_insight(customer)` $\rightarrow$ `GET /customers/{customer}/insights` (40s timeout).
3. `customers.py` normalizes the name (`_normalize_customer()`), fetches matching `Feedback` rows, converts them via `_row_to_record()`, and calls `build_insight(customer, records)` (`backend/llm/insights.py`).
4. If $\ge 2$ records, `build_insight()` sends `<records>` JSON to Gemini (`client.generate()`), filters out any points without valid `feedback_id`s, and falls back to `_fallback_summary()` if Gemini is unavailable.
5. Streamlit displays the summary, preferences, recurring issues, advisory next steps (with `#ID` pills), and `Supporting records`.
6. Typing a question in **Ask about this customer** calls `POST /customers/{customer}/chat` (`answer_question()` in `backend/llm/chat.py`) with the last 6 messages, optional sanitized `<insight>`, and `scope` (`"open"` or `"records_only"`). Linking `evidence` IDs ensures every customer-specific claim can be verified against the `Supporting records` table.

---

## PART 4 – API Communication Explained

### 4.1 Implemented Endpoints Table

| Feature | Method | Endpoint | Request Data | Response Data | Purpose |
| --- | --- | --- | --- | --- | --- |
| Health check | `GET` | `/` | None | `{"status": "ok"}` | Check if backend is alive |
| Informal note | `POST` | `/feedback/informal` | JSON: `text`, `created_at?`, `product_area?`, `customer?`, `anonymous`, `reporter?` | `FeedbackResponse` JSON (or `409` duplicate) | Save employee-reported note |
| List feedback | `GET` | `/feedback` | Query: `source`, `category`, `sentiment`, `theme`, `trust_level`, `date_from`, `date_to`, `limit`, `offset` | `{"total": int, "items": [FeedbackResponse]}` | Filter & paginate records |
| CSV import | `POST` | `/import/csv` | `multipart/form-data` (`file`) | `{"total", "saved", "duplicates", "failed", "errors": [...]}` | Batch import & report errors |
| List themes | `GET` | `/themes` | Query: `include_uncertain` (bool) | `[{"theme", "count", "official_count", "informal_count", "independent_reporters", "trend", "summary"}]` | Aggregate theme stats |
| Theme records | `GET` | `/themes/{theme}/records` | Path: `theme`; Query: `limit`, `offset` | `{"theme": str, "items": [FeedbackResponse]}` | Drill down into one theme |
| Demo reset | `POST` | `/demo/reset` | None | `{"status": "ok", "loaded": int}` | Reset DB to demo CSV |
| List customers | `GET` | `/customers` | None | `[{"customer": str, "record_count": int}]` | Populate customer dropdown |
| Customer insights | `GET` | `/customers/{customer}/insights` | Path: `customer` | `status`, `mode`, `record_count`, `summary`, `stated_preferences`, `recurring_issues`, `suggested_actions`, `record_ids`, ... | AI/rules customer insights |
| Customer chat | `POST` | `/customers/{customer}/chat` | Path: `customer`; JSON: `question`, `history?`, `insight?`, `scope?` | `status`, `mode`, `answer_type`, `customer`, `record_ids`, `answer`, `evidence`, `note?` | Grounded follow-up Q&A |

### 4.2 Core Web & API Concepts (In Plain Language)
1. **API (Application Programming Interface)**: A menu of rules/URLs that lets one program (Streamlit) ask another program (FastAPI) to do work.
2. **REST API**: A style of web API that uses URLs for resources (`/feedback`, `/themes`) and HTTP methods (`GET`, `POST`) for actions.
3. **FastAPI**: The Python framework running our backend server on port `8000`.
4. **HTTP Methods**: `GET` reads data (`/feedback`); `POST` sends data to create/process something (`/feedback/informal`, `/import/csv`). (`PUT`/`DELETE` are not used in SRUJAN.)
5. **HTTP Status Codes**: `200` = OK; `400` = bad request (e.g. invalid date or empty CSV); `404` = not found (unknown theme); `409` = conflict (duplicate informal note); `422` = Pydantic validation error; `500`/`502` = server/upstream error.
6. **JSON**: Lightweight text format (`{"key": "value"}`) used for all API responses and most requests.
7. **Request Body**: JSON data sent inside a `POST` request (e.g., `{"text": "App crashed", "anonymous": false}`).
8. **Query Parameters**: Key-value pairs after `?` in a `GET` URL (e.g., `/feedback?sentiment=negative&limit=50`).
9. **Response Body**: The JSON returned by FastAPI.
10. **API Client**: `dashboard/api_client.py`—wraps `requests` so UI code never builds URLs or catches network errors itself.
11. **Serialization**: Converting Python objects (`Feedback` ORM rows) into JSON (`FeedbackResponse`).
12. **`multipart/form-data`**: HTTP format used by `POST /import/csv` to send raw file bytes.
13. **CORS**: Browser security rule for cross-origin JS calls; not triggered by Streamlit because `requests` calls FastAPI from Python server-to-server.
14. **`localhost` / `127.0.0.1`**: Your own computer's loopback address.
15. **Port Number**: Doorway on your computer—FastAPI listens on `8000`, Streamlit on `8501`.
16. **Streamlit $\leftrightarrow$ FastAPI**: Python `requests` HTTP calls in `dashboard/api_client.py` targeting `API_URL` (`http://127.0.0.1:8000`).
17. **FastAPI $\leftrightarrow$ SQLite**: SQLAlchemy ORM sessions (`get_db()`) reading/writing `data/feedback.db`.
18. **If Backend Is Unavailable**: `api_client.check_health()` returns `(False, "Could not connect...")`, and `poc_app.py` shows a clean error banner with the `uvicorn` command instead of crashing.

---

## PART 5 – Database and SQLAlchemy

- **Database**: SQLite file `data/feedback.db` (`backend/database.py`).
- **Tables**: Only **one** table: `feedback` (`Feedback` class in `backend/models.py`).
- **Columns**:
  - `feedback_id` (`Integer`, **Primary Key**, auto-increment)
  - `source`, `trust_level`, `source_record_id` (nullable), `reporter_id` (nullable)
  - `created_at` (`DateTime(timezone=True)`), `text` (`Text`)
  - `product_area` (nullable), `customer` (nullable)
  - `category`, `sentiment`, `confidence` (`Float`), `theme`, `analysis_version`
  - `dedupe_key` (`String`, **Unique**, non-null)
- **Foreign keys / Relationships**: None (single-table design for simplicity and fast exhibition setup).
- **ORM (Object Relational Mapping)**: SQLAlchemy maps Python `Feedback(...)` objects to rows in `feedback`. Instead of writing `INSERT INTO feedback ...`, `process_and_save_feedback()` creates a `Feedback` object, calls `db.add(record)` and `db.commit()`, and SQLAlchemy generates the SQL safely.
- **Querying & Filtering (`build_feedback_query()` in `backend/routers/feedback.py`)**:
  ```python
  query = db.query(Feedback).filter(Feedback.sentiment == "negative")
  items = query.order_by(Feedback.created_at.desc(), Feedback.feedback_id.desc()).offset(0).limit(50).all()
  ```
- **Deduplication**: Before inserting, `process_and_save_feedback()` queries `Feedback.feedback_id` where `Feedback.dedupe_key == dedupe_key` (and also catches `IntegrityError` as a race-condition safety net).

---

## PART 6 – Technical Terminology Cheat Sheet

| Term | Simple Meaning | Why Used in SRUJAN | Concrete Example |
| --- | --- | --- | --- |
| **Frontend** | User-facing interface | Displays charts, tables, forms | `dashboard/poc_app.py` |
| **Backend** | Server-side logic & data | Runs pipeline, DB, LLM calls | `backend/main.py` |
| **API / REST** | Structured HTTP interface | Decouples UI from DB/ML | `GET /feedback`, `POST /import/csv` |
| **Endpoint** | Specific URL + HTTP method | Entry point for one action | `POST /customers/{customer}/chat` |
| **HTTP / JSON** | Web protocol / text data format | Standard request/response transport | `FeedbackResponse` JSON |
| **CRUD** | Create, Read, Update, Delete | Feedback storage & demo reset | `db.add()`, `db.query()`, `db.delete()` |
| **ORM / SQLite / SQLAlchemy** | Python objects $\leftrightarrow$ SQL rows | Zero-config DB without raw SQL | `Feedback` in `backend/models.py` |
| **Pipeline** | Ordered data-processing steps | Clean $\rightarrow$ dedupe $\rightarrow$ analyze $\rightarrow$ save | `process_and_save_feedback()` |
| **Deduplication** | Blocking identical repeats | Prevents double-counting imports | `make_dedupe_key()` (SHA-256) |
| **NLP / Sentiment Analysis** | Understanding emotion in text | Labels feedback positive/negative/neutral | `intelligence/sentiment.py` |
| **TF-IDF & N-grams** | Word/pair importance vectors | Turns text into numbers for ML | `TfidfVectorizer(ngram_range=(1, 2))` |
| **Logistic Regression** | Linear probability classifier | Fast, accurate text classification | `LogisticRegression(class_weight="balanced")` |
| **Training vs Inference** | Learning vs predicting | Fit once offline; predict in $< 200\text{ ms}$ | `train_sentiment.py` vs `get_sentiment()` |
| **Cross-validation / Stratified** | Rotating train/test splits | Reliable accuracy on small data | `StratifiedKFold(n_splits=5)` |
| **Class imbalance** | Unequal examples per class | 65 negative vs 14 positive rows | `class_weight="balanced"` |
| **Confidence threshold & Fallback** | Minimum certainty cutoff | Falls back to VADER if ML $< 0.55$ | `ML_CONFIDENCE_THRESHOLD = 0.55` |
| **Joblib & Lazy loading** | Save/load Python objects once | Fast startup & $< 200\text{ ms}$ calls | `_get_ml_model()` + `_ML_MODEL` |
| **Evidence grounding** | Linking claims to source IDs | Stops AI hallucinations | `evidence: [1, 2]` in `insights.py` & `chat.py` |
| **Unit / Integration testing / Pytest** | Automated code checks | Prevents regressions across edits | `pytest` (53 passing tests) |
| **Virtual environment (`.venv`)** | Isolated Python packages | Keeps dependencies reproducible | `.venv\Scripts\python.exe` |

---

## PART 7 – Important Design Decisions

1. **Separate Frontend & Backend**: Allows replacing Streamlit with React (`frontend/`) later without touching DB or ML; trade-off is running two processes.
2. **FastAPI over Streamlit-only**: Gives clean validation, API contracts, and multi-client support; trade-off is extra HTTP serialization.
3. **SQLite + SQLAlchemy**: Zero-setup single file for exhibition demos; trade-off is lower write concurrency than PostgreSQL.
4. **Separate `intelligence/` module**: Keeps NLP pure (`text -> labels`) and testable offline; trade-off is explicit path setup in `process.py`.
5. **Rules + ML hybrid**: Guards + category/theme rules handle domain keywords and non-English scripts; trade-off is maintaining keyword lists.
6. **TF-IDF + Logistic Regression over Transformers**: Runs offline on CPU in milliseconds with tiny memory; trade-off is weaker deep semantic understanding.
7. **Confidence threshold (`0.55`) + VADER fallback**: Avoids trusting uncertain ML guesses on small data; trade-off is more VADER fallbacks until more training data is added.
8. **Offline-first architecture**: Demo never crashes without internet; Gemini is strictly optional with automatic rules-based fallback.
9. **Evidence-linked insights**: Every point must cite a valid `feedback_id`, preventing fabricated claims.
10. **Separate trust levels (`official` vs `employee_reported`)**: Keeps unverified hallway notes transparent and never mixes them with verified records.

---

## PART 8 – Limitations and Honest Answers

| Limitation (Verified in Code) | Future Improvement |
| --- | --- |
| **Small, imbalanced ML dataset**: `labelled.csv` has 100 rows (`65` neg, `21` neu, `14` pos) and is also used by `evaluate.py`. | Collect 500+ balanced labelled rows and separate train/test CSVs. |
| **Hindi / Marathi / Hinglish**: `sentiment.py` guards route Devanagari and Hinglish to `"uncertain"`. | Add multilingual training data or dedicated Indic/Hinglish sentiment models. |
| **No per-record sentiment source in DB**: `feedback` table stores `sentiment` and category `confidence`, not whether sentiment came from ML, VADER, or Guard. | Add an optional `sentiment_source` column in a future schema version (v2+). |
| **Gemini dependency**: Insights and chat fall back to limited rules/messages if `GEMINI_API_KEY` is missing or quota is hit. | Support local/offline LLMs (e.g., Ollama) if needed. |
| **Scalability**: `get_theme_stats()`, `list_customers()`, and `get_records_by_ids()` load/scan records in Python; SQLite is single-file. | Move aggregations to SQL `GROUP BY` and migrate to PostgreSQL for 100k+ rows. |
| **CSV size cap**: `import_csv.py` caps uploads at 5 MB / 5,000 rows synchronously. | Use background task queues for larger batch imports. |
| **Security**: No user authentication/RBAC on FastAPI endpoints (designed for local/exhibition demo). | Add API authentication/JWT and rate limiting before public deployment. |
| **Dedupe limits**: Exact lowercased text + UTC date means slight wording edits create a new record. | Add fuzzy/semantic similarity checks if needed. |

---

## PART 9 – Technical Q&A Preparation (45 Questions)

### 1. Project Architecture
1. **What is SRUJAN in one sentence?** A feedback intelligence platform that unifies formal CSV feedback and informal employee notes, classifies them offline, and surfaces grounded themes and customer insights.
2. **Why separate Streamlit and FastAPI?** So the UI never touches the database directly and can be swapped out (e.g., for React) without changing business logic. (`dashboard/api_client.py` $\rightarrow$ `backend/main.py`)
3. **Why is it offline-first?** For reliable live demos without internet; only optional Gemini insights/chat need network access. (`intelligence/`, `backend/llm/client.py`)
4. **What are the three Contracts in `PROJECT_BRIEF.md`?** Contract 1: `feedback` DB table; Contract 2: `analyze(text)` 4-key dict in $< 200\text{ ms}$; Contract 3: REST JSON endpoints and `{"error", "details"}` shape.
5. **What does `analysis_version = "rules-v1"` mean?** A version tag stored on every `Feedback` row (`backend/pipeline/process.py`) to track which analyzer version produced the labels.

### 2. Frontend & Streamlit
6. **How does Streamlit talk to the backend?** Exclusively through `dashboard/api_client.py` using `requests`.
7. **Why does `api_client.py` return `(ok, data_or_error)` instead of raising?** So the UI never crashes with a Python traceback when the backend is stopped.
8. **How is customer chat history isolated per customer?** Stored in `st.session_state["customer_chats"][customer]` (`dashboard/components/customer_insights.py`).
9. **How is HTML injection prevented in custom cards?** Every dynamic string is wrapped in `html.escape()` before passing to `html_block()` (`dashboard/theme.py`).
10. **What does Presenter Mode do?** Injects CSS (`apply_presenter_mode()` in `theme.py`) to enlarge fonts and padding by ~15% for projector demos.

### 3. Backend & FastAPI
11. **Where does FastAPI start?** `app = FastAPI(..., lifespan=lifespan)` in `backend/main.py`, which runs `init_db()` on startup.
12. **How are validation errors formatted?** Custom handlers for `RequestValidationError` (422) and `StarletteHTTPException` in `backend/main.py` return `{"error": ..., "details": [...]}`.
13. **How does `POST /demo/reset` stay safe?** `reset_demo()` (`backend/routers/demo.py`) deletes and re-inserts inside one SQLAlchemy transaction, rolling back on any failure.
14. **How are customer name variants like `"Mr.Smith"` and `"Mr. Smith"` matched?** `_normalize_customer()` in `backend/routers/customers.py` strips, lowercases, and removes spaces and dots.
15. **What is a "strong signal" theme?** A theme with $\ge 3$ independent `employee_reported` reporters and $\ge 3$ informal notes (`poc_app.py`, `theme_stats.py`).

### 4. API Communication
16. **How does a CSV file travel to FastAPI?** Sent as `multipart/form-data` via `requests.request("POST", ..., files=files)` to `POST /import/csv`.
17. **What timeouts are used?** `10s` for normal endpoints, `40s` for `/customers/{c}/insights` and `/customers/{c}/chat` (`dashboard/api_client.py`).
18. **What happens on a duplicate informal note?** `create_informal_feedback()` returns HTTP `409 Conflict`, and `api_client.submit_informal()` shows `"This note was already submitted"`.
19. **How are pagination and filtering handled?** `GET /feedback` accepts query params (`source`, `category`, `sentiment`, `theme`, `trust_level`, `date_from`, `date_to`, `limit`, `offset`).
20. **Why is CORS not needed right now?** Streamlit's Python server calls FastAPI directly via `requests`, not from browser JavaScript.

### 5. Database & SQLAlchemy
21. **What database and ORM are used?** SQLite (`data/feedback.db`) with SQLAlchemy (`backend/database.py`, `backend/models.py`).
22. **Why `check_same_thread=False`?** FastAPI handles requests across threads, and SQLite's Python driver requires this flag for multi-threaded session usage (`backend/database.py`).
23. **How is `get_db()` managed?** It's a generator dependency that yields `SessionLocal()` and always calls `db.close()` in `finally`.
24. **How are timestamps stored?** Always converted to timezone-aware UTC (`_to_utc()` in `process.py`).
25. **Why is there only one table?** `feedback` holds all fields needed for Contract 1, avoiding joins and keeping SQLite fast for the POC.

### 6. Machine Learning & NLP
26. **How does the ML model classify sentiment?** `TfidfVectorizer(ngram_range=(1, 2))` converts text into unigram/bigram features, and `LogisticRegression` predicts probabilities for `negative`, `neutral`, `positive` (`intelligence/train_sentiment.py`).
27. **Which dataset trained it?** `sample_data/labelled.csv` (100 rows: 65 negative, 21 neutral, 14 positive).
28. **Why Logistic Regression instead of BERT/transformers?** Runs offline on CPU in milliseconds with tiny memory and no GPU needed.
29. **Why `class_weight="balanced"`?** To prevent the 65% `negative` majority class from drowning out `positive` (14%) and `neutral` (21%).
30. **Why is the confidence threshold `0.55`?** Predictions below 55% probability are routed to VADER fallback until a larger training dataset justifies lowering it (`ML_CONFIDENCE_THRESHOLD = 0.55` in `intelligence/sentiment.py`).
31. **Is VADER machine learning?** No—VADER (`vaderSentiment`) is a rule- and lexicon-based sentiment analyzer.
32. **What happens if the `.joblib` file is missing or corrupted?** `_get_ml_model()` catches the error, returns `None`, and `get_sentiment()` falls back to VADER.
33. **What does 85% 5-fold CV accuracy mean?** Using 5-fold stratified out-of-fold predictions (`cross_val_predict`), 85 of 100 records were classified correctly when each record was predicted by a model that never saw it during training (vs 65% for `DummyClassifier`).
34. **Why are Devanagari and Hinglish inputs marked `"uncertain"`?** Guard rules in `sentiment.py` catch them before ML/VADER because neither VADER nor the small English-heavy TF-IDF model reliably scores them.
35. **How is model loading kept fast?** `_get_ml_model()` loads `sentiment_tfidf_lr.joblib` once and caches it in `_ML_MODEL`, keeping `analyze()` well under `200 ms`.

### 7. Data Processing & AI Grounding
36. **How are duplicates prevented?** `make_dedupe_key()` (`backend/pipeline/dedupe.py`) hashes `(source + reporter_id + text + UTC date)` for informal notes, or `(source + source_record_id)` / `(text + UTC date + source)` for CSVs.
37. **How are invalid CSV rows handled?** `import_csv()` catches per-row `ValueError`s, rolls back only that row, and returns exact row numbers and reasons in `errors`.
38. **How do you ensure AI insights don't hallucinate?** `build_insight()` and `answer_question()` wrap `<records>` as untrusted data, require `feedback_id` citations, and strip any point whose IDs aren't in the customer's `record_ids`.
39. **What happens if Gemini is unavailable?** `client.generate()` raises `LLMUnavailable`; `insights.py` returns a rules-based summary and `chat.py` returns a safe fallback with a `note`.
40. **How does `scope="open"` vs `"records_only"` work in chat?** `"open"` allows general advice/drafting (`answer_type="general"` or `"mixed"`); `"records_only"` blocks general answers and forces `"I can only answer from this customer's feedback."` (`backend/llm/chat.py`).

### 8. Testing, Security & Scalability
41. **How are tests isolated from the live DB and Gemini API?** API tests use in-memory SQLite (`StaticPool`), and LLM/ML tests use `monkeypatch` so `pytest` runs 100% offline with no API key.
42. **How do you prevent regressions?** `pytest` runs 53 automated tests across `tests/test_*.py` before any merge.
43. **Is the API key ever exposed?** No—`GEMINI_API_KEY` is read from `os.getenv()` in `backend/llm/client.py` and never logged or sent to the dashboard.
44. **How would SRUJAN handle 100,000 records?** Switch SQLite to PostgreSQL, add indexes on `theme`/`customer`/`created_at`, move `get_theme_stats()` to SQL `GROUP BY`, and process large CSVs asynchronously.
45. **How would you deploy this?** Containerize FastAPI (`uvicorn`) and Streamlit (or a React frontend) behind Nginx/HTTPS with managed PostgreSQL and secret-managed `GEMINI_API_KEY`.

---

## PART 10 – 5-Minute Live Demo Script

1. **Overview (0:00–0:45)**: Click **Overview**. Point out the 4 KPI cards (`Total`, `Official`, `Employee-reported`, `Themes`), the bar & trend charts, and expand **"How SRUJAN analyses sentiment"** to show the offline TF-IDF + Logistic Regression (`0.55`) + VADER fallback pipeline.
2. **Add Feedback (0:45–1:45)**: Click **Add feedback**. Click an example chip or type `"Checkout crashed on mobile"`, select `"Mr. Smith"`, and submit. Explain that it travels `Streamlit -> api_client -> POST /feedback/informal -> dedupe -> analyze() -> SQLite` and is tagged `Employee-reported`.
3. **Upload CSV (1:45–2:30)**: Click **Upload CSV**. Upload `sample_data/messy_import_test.csv` and click **Import**. Highlight the 4 import summary cards (`Saved`, `Duplicates`, `Failed`) and the per-row error table (proving failed rows are never silently dropped).
4. **Records & Sentiment (2:30–3:15)**: Click **Records**. Filter by `Sentiment = negative` and `Trust level = employee_reported` to show live SQLite filtering and pagination.
5. **Themes & Evidence (3:15–4:00)**: Click **Themes and evidence**. Show a **Strong signal** badge ($\ge 3$ independent reporters), select a theme, and scroll to the linked feedback table.
6. **Customer Insights & Chat (4:00–5:00)**: Click **Customer insights**, select **Mr. Smith**, click **Generate insight** (point out `#ID` evidence tags and `Advisory` badge), then ask `"What did he complain about?"` and `"Draft a follow-up message"` in the chat panel.

### 10 Quick Demo-Time Questions to Expect
1. *Why are there two trust levels?* (To never mix unverified employee notes with official records.)
2. *What happens if I submit the exact same note twice?* (`409` duplicate blocked by SHA-256 `dedupe_key`.)
3. *Does this work without internet?* (Yes—classification, DB, and UI are 100% offline; only optional Gemini falls back.)
4. *How do I know the AI didn't make up that quote?* (Every point cites `#feedback_id` verified against the DB.)
5. *Why did this Hindi/short note say `uncertain`?* (Guard rules in `sentiment.py` prevent guessing on $< 3$ words or Devanagari.)
6. *Where is the ML model stored?* (`intelligence/models/sentiment_tfidf_lr.joblib`.)
7. *What if the ML model isn't confident?* (Below `0.55`, it falls back to VADER.)
8. *What happens if a CSV has bad rows?* (Valid rows save; bad rows are reported by row number.)
9. *Can employees see the backend API key?* (No, it only lives in the backend environment.)
10. *What happens if I stop the FastAPI server?* (Streamlit shows a clean connection banner instead of a traceback.)

---

## One-Page Quick Revision Sheet
- **Architecture**: `Streamlit (poc_app.py)` $\rightarrow$ `api_client.py` $\rightarrow$ `FastAPI (main.py)` $\rightarrow$ `process.py` + `dedupe.py` $\rightarrow$ `intelligence/analyze.py` $\rightarrow$ `SQLite (data/feedback.db)`.
- **Contracts**: (1) `feedback` table; (2) `analyze(text) -> {category, sentiment, confidence, theme}` $< 200\text{ ms}$; (3) 10 REST JSON endpoints + `{"error", "details"}`.
- **ML Sentiment**: `TfidfVectorizer(1,2)` + `LogisticRegression(balanced)` trained on `labelled.csv` (100 rows: 65 neg, 21 neu, 14 pos) $\rightarrow$ **85% 5-fold OOF accuracy, 0.8141 Macro F1** (vs Dummy 65% / 0.2626). Saved at `intelligence/models/sentiment_tfidf_lr.joblib`.
- **Inference Order**: Guards (`empty`, `<3 words`, `Devanagari`, `Hinglish`, `sarcasm`) $\rightarrow$ ML (`predict_proba >= 0.55`) $\rightarrow$ VADER fallback (`>= 0.35` pos, `<= -0.35` neg).
- **LLM Grounding**: `insights.py` (`MIN_RECORDS=2`) & `chat.py` (50 records, 6 history, 500-char question, `open`/`records_only` scope, `evidence` ID filtering, rules/safe fallback).
- **Tests**: `pytest` passes **53/53** offline tests with no API key required.
