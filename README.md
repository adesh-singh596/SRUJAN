# SRUJAN – Feedback Intelligence Platform

SRUJAN collects customer feedback from **CSV uploads** (`official`) and **informal employee notes** (`employee_reported`), deduplicates and classifies every record offline, groups feedback into themes with daily trends, and provides per-customer AI insights and follow-up chat grounded in real `feedback_id`s.

---

## A. Project Overview

### Major Features
- **Overview Dashboard**: Live record counts, top theme, strong-signal themes, charts, and a *"How SRUJAN analyses sentiment"* transparency expander.
- **Informal Feedback Capture (`Add feedback`)**: Employees log hallway or phone-call notes, always tagged `employee_reported` (with optional anonymous mode).
- **Batch CSV Import (`Upload CSV`)**: Uploads UTF-8 `.csv` files (up to 5 MB / 5,000 rows), deduplicates, and reports exact per-row errors.
- **Themes & Evidence (`Themes and evidence`)**: Aggregates themes, highlights strong signals ($\ge 3$ independent employee reporters and $\ge 3$ informal notes), and links every theme to raw records.
- **Records Explorer (`Records`)**: Filterable, paginated (50/page) feedback table.
- **Customer Insights & Follow-Up Chat (`Customer insights`)**: Per-customer AI summary and multi-turn chat (`open` or `records_only` scope) with `#feedback_id` evidence tags and automatic rules-based fallback.
- **Demo Reset**: One-click reload of synthetic demo data (`sample_data/demo_feedback.csv`).

### Technology Stack & Architecture
- **Frontend (`dashboard/`)**: Streamlit (`dashboard/poc_app.py`) + centralized dark theme (`dashboard/theme.py`). Talks only to the backend via `dashboard/api_client.py`.
- **Backend (`backend/`)**: FastAPI (`backend/main.py`) with Pydantic validation, deduplication (`backend/pipeline/dedupe.py`), and ingestion (`backend/pipeline/process.py`).
- **Intelligence (`intelligence/`)**: Offline classification (`intelligence/analyze.py`) combining rule-based category/theme matching (`category_rules.py`, `themes.py`) and an offline **TF-IDF + Logistic Regression** sentiment model (`intelligence/models/sentiment_tfidf_lr.joblib`) with **VADER** fallback (`intelligence/sentiment.py`).
- **Database (`data/feedback.db`)**: SQLite accessed through SQLAlchemy ORM (`backend/database.py`, `backend/models.py`).
- **Optional LLM (`backend/llm/`)**: Google Gemini REST calls via `urllib` (`backend/llm/client.py`) for customer insights and chat.

---

## B. Prerequisites

- **Mandatory**:
  - **Python 3.11+** (verified on Python 3.13.3 in `.venv`)
  - **Git** (to clone the repository)
  - Python packages listed in `requirements.txt` (FastAPI, Uvicorn, SQLAlchemy, Pandas, scikit-learn, joblib, vaderSentiment, Streamlit, Requests, Altair, Pytest, etc.)
- **Optional**:
  - **Google Gemini API key** (only required for AI-generated customer insights and AI chat replies; all other features—and rules-based fallbacks—work offline without a key)

---

## C. Downloading the Project

Open **PowerShell** or **Git Bash** and clone the repository:

```bash
git clone https://github.com/adesh-singh596/SRUJAN.git
cd SRUJAN
```
*(If you are working on the `chat` branch, switch to it with `git checkout chat`.)*

---

## D. Environment Setup

Run these commands from the repository root (`SRUJAN`).

### Option 1: Windows PowerShell

1. **Create a virtual environment** (an isolated folder `.venv` for this project's packages):
   ```powershell
   python -m venv .venv
   ```
2. **Activate the virtual environment**:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
   *(If PowerShell blocks script execution, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, then activate again.)*
3. **Upgrade `pip` and install dependencies**:
   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
4. **Set your Gemini API key (optional, for AI insights/chat)** in the same PowerShell window:
   ```powershell
   $env:GEMINI_API_KEY = "your-gemini-api-key-here"
   ```

### Option 2: Git Bash

1. **Create a virtual environment**:
   ```bash
   python -m venv .venv
   ```
2. **Activate the virtual environment**:
   ```bash
   source .venv/Scripts/activate
   ```
3. **Upgrade `pip` and install dependencies**:
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```
4. **Set your Gemini API key (optional, for AI insights/chat)** in the same Git Bash window:
   ```bash
   export GEMINI_API_KEY="your-gemini-api-key-here"
   ```

---

## E. Gemini API Key Configuration

1. **Where to get a key**: Create a free/paid API key in [Google AI Studio](https://aistudio.google.com/).
2. **Exact environment variable name**: `GEMINI_API_KEY` (read via `os.getenv("GEMINI_API_KEY", "")` in `backend/llm/client.py`).
3. **Optional LLM environment variables** (also read in `backend/llm/client.py`):
   - `LLM_ENABLED`: `"true"` by default; set to `"false"` to disable Gemini calls.
   - `LLM_MODEL`: defaults to `"gemini-3.5-flash-lite"`.
   - `LLM_FALLBACK_MODEL`: optional secondary model name if the primary model fails.
   - `LLM_TIMEOUT`: request timeout in seconds (default `"30"`).
4. **How it is loaded**: `backend/llm/client.py` reads directly from **OS environment variables** (`os.getenv`), **not** from `.env` or `.streamlit/secrets.toml` automatically. Set `GEMINI_API_KEY` in the **same terminal** where you start `uvicorn`.
5. **Template & Git safety**: A safe template is provided in `.env.example` (never put real keys in `.env.example`). `.env` is already listed in `.gitignore` so local secrets are never committed.
6. **Optionality & fallback**: Gemini is **optional**. If `GEMINI_API_KEY` is missing, invalid, or hits a quota/network error, `Customer insights` falls back to a rules-based summary and `Customer chat` returns a safe fallback message with the error reason in `note`.
7. **Verify the key is set (without printing the secret)**:
   - **PowerShell**: `if ($env:GEMINI_API_KEY) { "GEMINI_API_KEY is set" } else { "Not set" }`
   - **Git Bash**: `[ -n "$GEMINI_API_KEY" ] && echo "GEMINI_API_KEY is set" || echo "Not set"`

---

## F. Running the Application

SRUJAN runs as **two separate processes** in **two terminal windows** (both from the `SRUJAN` root with `.venv` activated).

> **Database setup**: No manual SQL migration is needed. Starting the FastAPI backend automatically runs `init_db()` (`backend/database.py`), creating `data/feedback.db` and the `feedback` table if they do not exist.

### Terminal 1 — Start the FastAPI Backend (`http://127.0.0.1:8000`)

**PowerShell:**
```powershell
.\.venv\Scripts\Activate.ps1
$env:GEMINI_API_KEY = "your-gemini-api-key-here"   # optional
python -m uvicorn backend.main:app --reload
```

**Git Bash:**
```bash
source .venv/Scripts/activate
export GEMINI_API_KEY="your-gemini-api-key-here"   # optional
python -m uvicorn backend.main:app --reload
```

You should see `Uvicorn running on http://127.0.0.1:8000` (API docs are available at `http://127.0.0.1:8000/docs`).

### Terminal 2 — Start the Streamlit Dashboard (`http://localhost:8501`)

**PowerShell:**
```powershell
.\.venv\Scripts\Activate.ps1
python -m streamlit run dashboard\poc_app.py
```

**Git Bash:**
```bash
source .venv/Scripts/activate
python -m streamlit run dashboard/poc_app.py
```

Streamlit will open `http://localhost:8501` in your browser.

---

## G. First-Time Usage

1. **Check API connection**: Look at the top-left sidebar pill—it should show a green **`API connected`** indicator.
2. **Load Demo Data (recommended first step)**: In the sidebar under **Demo tools**, check **"Replace all data with the demo dataset"** and click **Reset demo data** (loads synthetic records from `sample_data/demo_feedback.csv`).
3. **Explore Overview**: View record counts, top theme, daily trend chart, and expand **"How SRUJAN analyses sentiment"** to inspect the offline TF-IDF + Logistic Regression + VADER pipeline.
4. **Add Feedback Manually**: Open **Add feedback**, click an example chip or type a note, optionally pick/add a customer, and click **Submit feedback**. Notes are saved as `employee_reported`.
5. **Upload a CSV**: Open **Upload CSV**, download the sample CSV or upload `sample_data/messy_import_test.csv`, and click **Import** to see `Total`, `Saved`, `Duplicates`, and per-row `Failed` errors.
6. **View Records & Sentiment**: Open **Records** to filter by source, category, sentiment, trust level, theme, or UTC date range.
7. **Themes & Evidence**: Open **Themes and evidence** to inspect strong-signal themes and drill down to linked records.
8. **Customer Insights & Chat**: Open **Customer insights**, select a customer (e.g., `Mr. Smith`), click **Generate insight**, and ask follow-up questions in **Ask about this customer**. *(Requires `GEMINI_API_KEY` + internet for AI mode; otherwise uses fallback mode.)*

---

## H. Troubleshooting

- **`python` not recognized**: Install Python 3.11+ from python.org and check **"Add python.exe to PATH"**, or open a new terminal after installing.
- **PowerShell activation blocked (`running scripts is disabled`)**: Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once in PowerShell, then re-run `.\.venv\Scripts\Activate.ps1`.
- **Dependency installation fails**: Make sure `.venv` is activated before running `pip install -r requirements.txt` and ensure you have internet access for `pip`.
- **Port `8000` or `8501` already in use**: Close any old `uvicorn` / `streamlit` terminal, or pass a different port (`--port 8001` for `uvicorn`, `--server.port 8502` for `streamlit`; if changing the backend port, also set `API_URL=http://127.0.0.1:8001` before starting Streamlit).
- **`API not reachable` in Streamlit**: Make sure Terminal 1 (`python -m uvicorn backend.main:app --reload`) is running without errors before using the dashboard.
- **`GEMINI_API_KEY is not set` / AI unavailable**: Ensure you used `$env:GEMINI_API_KEY = "..."` (PowerShell) or `export GEMINI_API_KEY="..."` (Git Bash) in the **same terminal** where `uvicorn` is running, then restart `uvicorn`.
- **Gemini `404` or `429` error**: If the default model (`gemini-3.5-flash-lite`) is unavailable for your key, set `LLM_MODEL` (e.g., `gemini-2.5-flash`) or `LLM_FALLBACK_MODEL` in the `uvicorn` terminal. `429` indicates rate-limit/quota exhaustion.
- **Database errors**: Ensure you run `uvicorn` from the repository root (`SRUJAN`) and that `data/` is writable.
- **Running the test suite**:
  ```powershell
  .\.venv\Scripts\python.exe -m pytest -v
  ```
  All tests run offline with mocked LLM calls and do not require `GEMINI_API_KEY`.

---

## I. Security and Configuration Notes

- **Never commit `.env` or API keys**: `.gitignore` excludes `.env`, `data/`, and `.venv/`. Keep `.env.example` free of real credentials.
- **Local storage**: All feedback records are stored locally in `data/feedback.db` (SQLite).
- **Offline vs Online**:
  - **100% Offline**: Feedback ingestion, deduplication, category/theme/ML+VADER sentiment classification, SQLite storage, and all dashboard charts/tables.
  - **Requires Internet + `GEMINI_API_KEY`**: AI-generated Customer Insights and AI Customer Chat (automatically fall back when offline).
