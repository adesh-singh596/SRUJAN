PROJECT BRIEF (v2)
 
WHAT WE ARE BUILDING
A Feedback Intelligence Platform for the SRUJAN exhibition (live demo with
visitors). It collects customer feedback from a CSV upload and from an
"informal capture" form (employees log feedback from unofficial
conversations), cleans it into one format, classifies it, groups it into
themes, and shows a dashboard where every theme links to the original
feedback records. Data is DUMMY (fictional company: QuickBite (fictional food-delivery app)).
 
TEAM ROLES AND FOLDERS (edit only your own folder)
A Backend/integration (lead): backend/
B Analysis: intelligence/
C Dashboard: dashboard/
D Data, QA, docs: sample_data/, tests/, docs/
 
STACK
Python 3.11, FastAPI, SQLite via SQLAlchemy, Pandas, scikit-learn, VADER,
Streamlit + Plotly (temporary UI; will be replaced by a custom UI later).
No new libraries without lead approval. Everything must run OFFLINE.
 
ARCHITECTURE RULES
- The UI talks ONLY to the API. It never touches the database or analysis code.
- Analysis is a pure function: text in, labels out. No database or API calls.
- Flow: UI -> API -> Pipeline (validate, clean, dedupe) -> Analysis -> Database.
 
CONTRACT 1: DATABASE TABLE "feedback"
feedback_id (int, auto), source (str), trust_level ("official" or
"employee_reported"), source_record_id (str, nullable), reporter_id (str,
nullable; "anonymous" if hidden), created_at (UTC datetime), text (str),
product_area (str, nullable), customer (str, nullable),
category (bug|feature_request|complaint|suggestion|praise|question|uncertain),
sentiment (positive|neutral|negative|uncertain), confidence (float 0-1),
theme (str), analysis_version (str), dedupe_key (str, unique)
 
CONTRACT 2: ANALYSIS FUNCTION (intelligence/analyze.py)
analyze(text: str) -> {"category": str, "sentiment": str,
"confidence": float, "theme": str}
Themes come from sample_data/taxonomy.json. If unsure, use "uncertain".
Must run in under 200 ms per record.
 
CONTRACT 3: API ENDPOINTS (all return JSON)
POST /import/csv (file) -> {"total","saved","duplicates","failed",
  "errors":[{"row","reason"}]}
POST /feedback/informal {"text","created_at"?,"product_area"?,"customer"?,
  "anonymous":bool} -> one feedback record
GET /feedback?source=&category=&sentiment=&theme=&trust_level=
  &date_from=&date_to=&limit=&offset= -> {"total","items":[record]}
GET /themes -> [{"theme","count","official_count","informal_count",
  "independent_reporters","trend":[{"date","count"}],"summary"}]
GET /themes/{theme}/records -> {"theme","items":[record]}
POST /demo/reset -> {"status":"ok","loaded":int}
Errors always look like: {"error": "message", "details": []}
 
CSV FORMAT
Required column: text. Optional: created_at, source, customer,
product_area, source_record_id.
 
DEDUPE RULE
dedupe_key = hash of (source + source_record_id) if present, otherwise hash of
(lowercased trimmed text + created_at date + source).
 
for v2 
DEDUPE RULE
Informal notes: dedupe_key = hash of (source + reporter_id (empty if null)
+ lowercased trimmed text + created_at date). The same person repeating the
same note on the same day is a duplicate; different people are not.
Other sources: hash of (source + source_record_id) if present, otherwise
hash of (lowercased trimmed text + created_at date + source).



NON-NEGOTIABLE RULES
1. Never invent customer quotes; summaries only use linked records.
2. Informal feedback is always labelled employee_reported, never mixed in as
   verified.
3. Failed rows are reported, never silently dropped.
4. Suggested actions are advisory.
5. Keep code simple, commented, and runnable. Prefer small functions.
6. Do not change the contracts above. If you think one must change, STOP and
   tell me so I can ask the team lead.

v2 CHANGES
- Contract 1: optional CSV columns also include trust_level and reporter.
  Dates: YYYY-MM-DD is ISO; slash/dash/dot dates are read DAY FIRST
  (03/04/2026 = 3 April); unrecognised dates fail the row with the reason
  "date not recognised (use YYYY-MM-DD or DD/MM/YYYY)".
- Contract 3: POST /feedback/informal accepts an optional reporter; informal
  notes are always employee_reported; "anonymous" overrides a typed name. A
  repeated informal note (same reporter, same text, same day) returns HTTP 409
  {"error": "Duplicate feedback", "details": []}. GET /themes/{theme}/records
  returns 50 records by default (max 200); clients pass limit and show
  "Showing N of M".
- New endpoints: GET /customers -> [{"customer","record_count"}];
  GET /customers/{customer}/insights (status ok or insufficient_data; mode
  llm, fallback or none; points carry evidence IDs validated against the
  customer's records); POST /customers/{customer}/chat with body
  {question, history, insight?, scope?} returning {status, mode, answer,
  answer_type, evidence}.
- LLM layer (backend/llm): Gemini via urllib; environment variables
  GEMINI_API_KEY, LLM_MODEL, LLM_FALLBACK_MODEL (optional), LLM_TIMEOUT,
  LLM_ENABLED; busy errors (429/5xx) are retried, then a rules-based fallback
  is returned; the LLM never touches the database.
- Analysis: rules for category and theme; sentiment from a trained logistic
  regression model with a rules fallback; known weakness: sarcasm. Reported
  accuracy: the 100% figure is in-sample (its texts overlap the demo data) and
  is an upper bound until the held-out evaluation in Part 4 is reported.
