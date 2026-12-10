# SRUJAN – Feedback Intelligence Platform

SRUJAN collects customer feedback from **CSV uploads** (`official`) and **informal employee notes** (`employee_reported`), deduplicates and classifies every record offline, groups feedback into themes with daily trends, and provides per-customer AI insights and follow-up chat grounded in real `feedback_id`s.

---

## Quick Start (Windows)

```powershell
# 1. Clone and enter the repository (mandatory)
git clone https://github.com/adesh-singh596/SRUJAN.git
cd SRUJAN

# 2. Create & activate virtual environment, install dependencies (mandatory)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 3. Optional: enable Gemini AI insights & chat (skip for offline-only mode)
$env:GEMINI_API_KEY = "your-gemini-api-key-here"

# 4. Terminal 1: Start FastAPI backend (creates data/feedback.db automatically)
python -m uvicorn backend.main:app --reload
```

In a **second terminal** (`.\.venv\Scripts\Activate.ps1`):
```powershell
python -m streamlit run dashboard\poc_app.py
```
Open `http://localhost:8501`, then click **Reset demo data** in the sidebar under **Demo tools** to load sample records.

---

## A. Project Overview

### Major Features
- **Overview Dashboard**: Live record counts, top theme, strong-signal themes, charts, and a *"How SRUJAN analyses sentiment"* transparency expander.
- **Informal Feedback Capture (`Add feedback`)**: Employees log hallway or phone-call notes, always tagged `employee_reported` (with optional anonymous mode).
- **Batch CSV Import (`Upload CSV`)**: Uploads UTF-8 `.csv` files (up to **5 MB** / **5,000 rows**), deduplicates, and reports exact per-row errors.
- **Themes & Evidence (`Themes and evidence`)**: Aggregates themes, highlights strong signals ($\ge 3$ independent employee reporters and $\ge 3$ informal notes), and links every theme to raw records.
- **Records Explorer (`Records`)**: Filterable, paginated (50/page) feedback table.
- **Customer Insights & Follow-Up Chat (`Customer insights`)**: Per-customer AI summary and multi-turn chat (`open` or `records_only` scope) with `#feedback_id` evidence tags and automatic rules-based fallback.
- **Demo Reset**: One-click reload of synthetic demo data (`sample_data/demo_feedback.csv`).

### Offline vs. Internet-Dependent Features

| Feature | Runs Offline? | Notes |
| --- | --- | --- |
| Feedback ingestion & SHA-256 deduplication | Yes | Local SQLite (`data/feedback.db`) |
| Category, theme & ML + VADER sentiment | Yes | Local rules, taxonomy JSON & `.joblib` model |
| Overview, Themes, Records & CSV import | Yes | Talks only to local FastAPI (`127.0.0.1:8000`) |
| Customer Insights (rules-based fallback) | Yes | Used automatically if Gemini is unavailable |
| Customer Insights & Chat (AI mode) | **No** | Requires internet + `GEMINI_API_KEY` |

---

## B. Project Directory Structure

```text
SRUJAN/
├── backend/                  # FastAPI server, SQLite DB, pipeline, and optional Gemini client
│   ├── main.py               # FastAPI app entry point, lifespan DB init, error handlers
│   ├── database.py           # SQLAlchemy engine & SessionLocal (data/feedback.db)
│   ├── models.py             # Feedback ORM table definition
│   ├── schemas.py            # Pydantic request/response schemas
│   ├── pipeline/             # Validation, SHA-256 deduplication, and ingestion
│   ├── routers/              # API routes (feedback, import_csv, themes, demo, customers)
│   ├── services/             # Theme aggregation and trend calculations
│   └── llm/                  # Optional Gemini client, customer insights, and chat
├── intelligence/             # Pure offline NLP & ML classification module
│   ├── analyze.py            # Main analyze(text) contract entry point
│   ├── sentiment.py          # Guard rules -> ML TF-IDF+LR (>= 0.55) -> VADER fallback
│   ├── category_rules.py     # Rule-based category classifier & confidence score
│   ├── themes.py             # Keyword matching against sample_data/taxonomy.json
│   ├── train_sentiment.py    # Offline 5-fold CV training script for ML sentiment
│   ├── evaluate.py           # Offline evaluation script against sample_data/labelled.csv
│   └── models/               # Saved sentiment_tfidf_lr.joblib artifact
├── dashboard/                # Streamlit frontend UI
│   ├── poc_app.py            # Streamlit entry point and main pages
│   ├── api_client.py         # HTTP client (only file in dashboard/ calling FastAPI)
│   ├── theme.py              # Shared dark-mode CSS, cards, badges, and table styling
│   └── components/           # Customer Insights & follow-up chat UI component
├── sample_data/              # Taxonomy, demo CSV, messy test CSV, and labelled dataset
├── tests/                    # Offline pytest unit & integration test suite (53 tests)
├── docs/                     # Project brief and technical Q&A guide
├── .env.example              # Safe template for environment variables
├── .gitignore                # Excludes .venv/, data/, .env, __pycache__/
└── requirements.txt          # Pinned Python dependencies
```

---

## C. Architecture & Data Flow

### 1. Feedback Ingestion Flow
```text
User (Browser)
  → Streamlit Dashboard (dashboard/poc_app.py)
  → API Client (dashboard/api_client.py)
  → FastAPI Endpoint (backend/routers/feedback.py or import_csv.py)
  → Validation & Deduplication (backend/pipeline/process.py, dedupe.py)
  → Intelligence Pipeline (intelligence/analyze.py)
  → SQLite Database (data/feedback.db via SQLAlchemy)
  → JSON API Response
  → Dashboard UI Update
```
1. **Streamlit Dashboard** collects user input (manual note or `.csv` file) and passes it to `dashboard/api_client.py`—the UI never touches SQLite or `intelligence/` directly.
2. **FastAPI** validates the request with Pydantic (`backend/schemas.py`) or CSV checks (`backend/routers/import_csv.py`).
3. **Validation & Deduplication** computes a SHA-256 `dedupe_key` (`make_dedupe_key()`) and skips duplicates before classification.
4. **Intelligence Pipeline** runs `analyze(text)` offline to assign `category`, `sentiment`, `confidence`, and `theme`.
5. **SQLite** persists the `Feedback` row, and FastAPI returns JSON back to Streamlit.

### 2. Gemini Request Flow (Customer Insights & Chat)
- **Customer Insights (`GET /customers/{customer}/insights`)**: `backend/routers/customers.py` fetches matching records for the normalized customer name and calls `build_insight()` (`backend/llm/insights.py`). If `>= 2` records exist and Gemini is configured, `backend/llm/client.py` calls the Gemini REST API via `urllib`, filters out any points without valid `feedback_id` citations, and falls back to a rules-based summary if Gemini is unavailable.
- **Customer Chat (`POST /customers/{customer}/chat`)**: `answer_question()` (`backend/llm/chat.py`) caps input to 50 recent records, 6 history messages, and 500-character questions, optionally attaches a sanitized `<insight>` summary, and enforces `evidence` ID validation and `scope` (`"open"` or `"records_only"`). If Gemini fails or returns invalid JSON, it returns a safe fallback message with the error reason in `note`.

---

## D. ML Sentiment Analysis

SRUJAN uses a **hybrid offline sentiment pipeline** in `intelligence/sentiment.py`—completely separate from the optional cloud Gemini integration:

1. **Training Dataset**: `sample_data/labelled.csv` (**100 rows** total: `65` negative, `21` neutral, `14` positive across `en`, `hi_en`, `hi`, `mr`).
2. **Columns Used**: `text` (feedback text) and `true_sentiment` (ground-truth label). The `language` column is **not** used as a model feature.
3. **Feature Extraction (TF-IDF)**: `TfidfVectorizer(ngram_range=(1, 2), lowercase=True)` converts text into numerical vectors using word unigrams and bigrams.
4. **Classifier (Logistic Regression)**: `LogisticRegression(class_weight="balanced", max_iter=1000, random_state=42)` predicts probabilities across the 3 classes: `positive`, `negative`, and `neutral`.
5. **Pre-Trained Artifact**: The model is **not** trained at application startup. It is trained offline via `python intelligence/train_sentiment.py` and saved to `intelligence/models/sentiment_tfidf_lr.joblib`, then loaded lazily once at runtime.
6. **Confidence Threshold (`0.55`) & VADER Fallback**:
   - First, rule-based guards in `get_sentiment()` return `"uncertain"` for empty text, `< 3` words, mostly Devanagari script, Hinglish words, or sarcasm markers.
   - Next, `_predict_ml()` calls `predict_proba()`. If the highest class probability is **$\ge 0.55$**, that ML prediction is returned.
   - If confidence is **$< 0.55$** (or if the `.joblib` file is missing/corrupted or raises an error), SRUJAN automatically falls back to **VADER** (`vaderSentiment` + domain lexicon + negative phrase rules, thresholding at `>= 0.35` positive and `<= -0.35` negative).
7. **Dataset Limitations**: Because `labelled.csv` has only 100 imbalanced rows (with only 14 `positive` and 21 `neutral` examples across 4 languages), the model should be treated as an early prototype; `0.55` threshold routing to VADER helps avoid overconfident errors on unseen or out-of-domain phrasing.

---

## E. Prerequisites & Installation

### Prerequisites
- **Mandatory**: Python 3.11+ (tested on Python 3.13.3), Git, and packages in `requirements.txt`.
- **Optional**: Google Gemini API key (only for AI Customer Insights and Chat).

### 1. Download the Project
```bash
git clone https://github.com/adesh-singh596/SRUJAN.git
cd SRUJAN
```
*(If working on the `chat` branch, run `git checkout chat`.)*

### 2. Environment Setup

#### Windows PowerShell
```powershell
# Mandatory: create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Mandatory: upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# Optional: set Gemini API key in the same terminal where uvicorn will run
$env:GEMINI_API_KEY = "your-gemini-api-key-here"
```

#### Windows Git Bash
```bash
# Mandatory: create and activate virtual environment
python -m venv .venv
source .venv/Scripts/activate

# Mandatory: upgrade pip and install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# Optional: set Gemini API key in the same terminal where uvicorn will run
export GEMINI_API_KEY="your-gemini-api-key-here"
```

---

## F. Gemini API Key Configuration (Optional)

- **Where to get a key**: [Google AI Studio](https://aistudio.google.com/).
- **Environment variables** read in `backend/llm/client.py`:
  - `GEMINI_API_KEY`: Your API key (never commit to Git).
  - `LLM_ENABLED`: `"true"` (default) or `"false"`.
  - `LLM_MODEL`: Defaults to `"gemini-3.5-flash-lite"`.
  - `LLM_FALLBACK_MODEL`: Optional backup model name.
  - `LLM_TIMEOUT`: Request timeout in seconds (default `"30"`).
- **Important**: `backend/llm/client.py` reads `os.getenv(...)` directly—it does **not** load `.env` or `.streamlit/secrets.toml` automatically. Export `GEMINI_API_KEY` in the **same terminal** where you launch `uvicorn`.
- **Verify without printing the key**:
  - PowerShell: `if ($env:GEMINI_API_KEY) { "GEMINI_API_KEY is set" } else { "Not set" }`
  - Git Bash: `[ -n "$GEMINI_API_KEY" ] && echo "GEMINI_API_KEY is set" || echo "Not set"`

---

## G. Running the Application

Open **two separate terminals** in the `SRUJAN` root with `.venv` activated. Starting `uvicorn` automatically initializes `data/feedback.db`.

### Terminal 1 — FastAPI Backend (`http://127.0.0.1:8000`)
- **PowerShell**: `python -m uvicorn backend.main:app --reload`
- **Git Bash**: `python -m uvicorn backend.main:app --reload`

### Terminal 2 — Streamlit Dashboard (`http://localhost:8501`)
- **PowerShell**: `python -m streamlit run dashboard\poc_app.py`
- **Git Bash**: `python -m streamlit run dashboard/poc_app.py`

### Running Tests (Offline, No API Key Needed)
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## H. Troubleshooting

- **`python` not recognized**: Install Python 3.11+ with **"Add python.exe to PATH"** checked and reopen your terminal.
- **PowerShell activation blocked**: Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, then re-run `.\.venv\Scripts\Activate.ps1`.
- **Dependency installation errors**: Ensure `.venv` is active and you have internet access for `pip install -r requirements.txt`.
- **Port `8000` or `8501` in use**: Stop the existing process or pass `--port 8001` to `uvicorn` (and set `API_URL=http://127.0.0.1:8001` before starting `streamlit --server.port 8502`).
- **`API not reachable` in Streamlit**: Start Terminal 1 (`uvicorn`) before using the dashboard.
- **Gemini key not detected / `404` / `429`**: Set `GEMINI_API_KEY` in the **same** terminal as `uvicorn` and restart `uvicorn`. If `gemini-3.5-flash-lite` returns `404`, set `LLM_MODEL` (e.g., `gemini-2.5-flash`) or `LLM_FALLBACK_MODEL`. `429` indicates rate/quota limits.
- **Missing database or model artifact**: `data/feedback.db` is created automatically on backend startup; if `intelligence/models/sentiment_tfidf_lr.joblib` is missing, sentiment classification falls back to VADER (or regenerate it with `python intelligence/train_sentiment.py`).
- **CSV upload validation errors**: Files must be `.csv`, UTF-8 encoded, $\le 5\text{ MB}$, $\le 5,000$ rows, and include a `text` column. Individual rows with blank `text`, invalid `trust_level` (must be `official` or `employee_reported`), invalid `created_at`, or `reporter` $> 100$ chars are reported in the failed-rows table.

---

## I. Security & Safety Notes

- Never commit `.env` or real API keys (`.gitignore` excludes `.env`, `data/`, and `.venv/`).
- Keep `.env.example` free of real credentials.
- All feedback data is stored locally in `data/feedback.db`.
- `employee_reported` notes are always labelled informal/unverified and never mixed in as verified.


---

<div align="center">

**Built with curiosity, collaboration, and code.**

*Turning customer feedback into meaningful insights.*

</div>

