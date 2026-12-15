# tests/ (Part D)

## Run

```powershell
pip install -r tests\requirements-test.txt     # pytest, requests, pandas (already in the root requirements.txt)

pytest tests\test_sample_data.py -v            # no backend needed: checks the CSV and JSON files
pytest tests\test_analyze.py -v                # no backend needed: checks intelligence/analyze.py

# the rest talk to a RUNNING backend:
python -m uvicorn backend.main:app             # terminal 1
pytest tests -v                                # terminal 2
```

If the backend is not running, the API tests are **skipped** (not failed) and say why.
Use another address with `$env:API_URL = "http://127.0.0.1:8001"`.

**Warning:** `test_demo_path.py` calls `POST /demo/reset`, which wipes the database. Never run it against data you care about.
The other API tests add their own uniquely-tagged rows and do not wipe anything.

## What each file checks

| File | Checks | Needs backend |
|---|---|---|
| `test_sample_data.py` | demo CSV, taxonomy, labelled set and messy file are well-formed | no |
| `test_analyze.py` | Contract 2: shape, under 200 ms, no crash on strange input, honest on Hinglish/Marathi/sarcasm | no |
| `test_csv_import.py` | `POST /import/csv`: good, bad, empty rows, dates, Hindi text, `trust_level` and `reporter` columns | yes |
| `test_dedupe.py` | the dedupe rules, including the informal-note rule (same reporter, same note, same day) | yes |
| `test_api_contract.py` | every endpoint's shape, filters, paging, error format | yes |
| `test_demo_path.py` | the five-step demo from `docs/DEMO_SCRIPT.md` | yes (resets data) |

The API tests are black-box: they only use HTTP, never import `backend/` code.

## Expected result on `main` (10 December 2026)

Everything passes (216 passed, 2 xfailed with the backend running, on `main` commit `5fa949c`). The two **expected failures** (`xfail`) are real findings, not test bugs:
the sarcasm line B must fix, and a day-first date with a time (`17-11-2026 14:30`) that the importer rejects. See `docs/OPEN_QUESTIONS_FOR_LEAD.md`.
When one gets fixed pytest shows `XPASS`: remove its `xfail` mark.

The tests also guard the data: `test_demo_files_can_be_regenerated_exactly` fails if a file in `sample_data/` was edited by hand instead of through `generate_data.py`.

## Suggested lines for the root README (lead owns it)

```
## Tests
Start the backend, then run `pytest tests -v`. Details: tests/README.md
```
