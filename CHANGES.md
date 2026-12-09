# Integration and final checks: 9 December 2026

Branch `finalize` brings everything together on top of `main` (which already
had the frontend, PR #9, and Afreen's LLM work, PR #10):

- **Merged:** `backend-connection` (dhamey1: `/model-info`,
  `/predictions/{id}`, the likely range in `/predict`, `baseline-v3`, the
  median baseline, `residuals.png`, CI) and `display-fixes` (range on the
  Results page, plain-text explanations, `frontend/.gitignore`).
- **LLM fixes on top of PR #10:**
  - The rewrite retry now sends Gemini its rejected answer.
  - The answer check accepts "22.2." at the end of a sentence and is no
    longer tripped by the required wording "not verified real sales". It
    also flags Markdown.
  - The unused import that failed ruff is removed.
  - All three prompts ask for plain text.
  - v3 describes the likely range, which `/explain` now passes to Gemini.
- **CI:** a frontend job (`npm ci`, lint, build) next to the backend job.
- **README:** frontend, explanations table, prompts, answer checks and the
  two-terminal run guide.

Checked on 9 December 2026:

- **Tests:** 66 pytest tests pass and ruff is clean. `npm run lint` passes (4
  warnings, no errors) and `npm run build` succeeds.
- **Live run** of every endpoint with real Gemini, using exactly the
  requests the frontend sends:
  - CORS allows the frontend's address.
  - Out-of-range vehicles get warnings.
  - A blank field returns a 422 that names the field.
  - Explanations include the range, are plain text and never say miles.
  - A repeated `/explain` is served from the database in 0.01 s.
  - A prompt-injection question didn't change the number.
- **`scripts/compare_prompts.py`:** v3 passed the checks on all 5 test
  vehicles on the first try. v1 and v2 kept saying "miles"; most of those
  answers were rewritten after one retry, but vehicle 1 failed under both.
- **Limit:** Gemini's free tier allows 15 requests per minute, and one
  explanation takes 2–3 requests. Past that, `/explain` returns 503 and the
  page shows "Try again".

---

# Repository changes: 5 December 2026

This file records the cleanup and integration done on 5 December 2026. Read
**"What you need to do"** first: the Git history was rewritten.

## What you need to do

The `.venv` folder (about 31,000 files) was removed from the Git history, so
the commit IDs of `main`, `llm-integration`, `add-database-setup` and
`backend` have changed. Commits up to and including `44f2bf5d` ("redid the
readme") are unchanged, as are `fronend` and `master`.

**Re-clone the repository** (easiest):

```bash
git clone https://github.com/AndrewManteza/carSalesTurnTime
```

Or, in your existing clone, after saving any uncommitted work:

```bash
git fetch origin
git checkout main
git reset --hard origin/main
# repeat for any other branch you use, e.g.
git checkout llm-integration && git reset --hard origin/llm-integration
```

**Do not merge or push a branch made from the old history.** It would bring
`.venv` back. If you have unpushed work on an old branch, rebase only your
own commits onto the new branch, e.g.
`git rebase --onto origin/main <last-old-commit-before-your-work> your-branch`,
or ask Andrew.

Then set up the backend again (`.venv` is no longer in the repo):

```bash
cd backend
python -m venv .venv          # Python 3.11+, 3.12 recommended
.venv\Scripts\activate        # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env        # set DATABASE_URL and GEMINI_API_KEY
pytest -q                     # 32 tests should pass
```

## Branches

| Branch | Now |
|---|---|
| `main` | Contains everything: backend, Gemini explainer, database dump, all fixes below. Work from here. |
| `llm-integration` | Merged into `main`. |
| `add-database-setup` | Rebased onto `main`, fixed, then merged into `main`. |
| `backend` | History rewritten to remove `.venv`; superseded by `main`. |
| `fronend` | Unchanged. Still identical to the old `main`. |

## Changes

### 1. Database dump matched to the backend

The old `database/car_predictor_dump.sql` had a flat `predictions` table
(`predicted_turnaround_time`, one column per vehicle field), but the backend
(`backend/app/db.py`) stores `vehicle` and `model_features` as JSON plus
`predicted_turnaround_days`, `model_name`, `model_version` and
`mlflow_run_id`. `/predict` failed against the old dump.

- The dump was regenerated from the tables the backend creates, loaded with
  `scripts/load_historical.py` (80,996 `historical_vehicles` rows, empty
  `predictions`).
- The dump no longer contains `CREATE DATABASE ... LOCALE 'English_Canada.1252'`,
  which only restored on Windows. `scripts/load_dump.ipynb` now creates
  `car_predictor` and restores into it.
- `backend/testdb.ipynb` uses the new `predictions` columns and deletes only
  the test row it inserts. Notebook outputs (with local file paths) were
  cleared.
- Checked by restoring the dump into a fresh PostgreSQL 19 database and
  calling `/health`, `/predict`, `/similar`, `/compare` and `/explain`.

### 2. Vehicle-type price multipliers fixed

`backend/data/synthetic_Creation.py` keyed `model_multipliers` by car names
("Toyota Corolla", ...), but `Vehicle_Model` contains Bus, Car, Motorcycle,
SUV, Truck and Van. Nothing matched, so every row got 1.0 and vehicle type
never affected price.

New multipliers (relative to a car):

| Car | Van | SUV | Truck | Bus | Motorcycle |
|---|---|---|---|---|---|
| 1.00 | 1.10 | 1.25 | 1.35 | 1.80 | 0.60 |

The generator now raises an error for any `Vehicle_Model` without a
multiplier, instead of silently using 1.0.

`Full_synthetic.csv` was regenerated with the same seed (42). Only
`Average_Price_Sold` and `Last_Price_Sold` changed (non-Car rows).
`Turnaround_Time`, the dates and all other columns are identical, because
turnaround depends on the price *ratio*, which the multiplier doesn't change.

### 3. Model retrained: `baseline-v2`

Retrained on the regenerated data with `backend/scripts/train_model.py`
(same features, same time-based split).

| Metric (test set) | baseline-v1 | baseline-v2 |
|---|---|---|
| MAE | 5.5951 | 5.5951 |
| RMSE | 7.0355 | 7.0347 |
| R² | 0.7615 | 0.7616 |

No change is expected: the target is the same, and the generator's 7-day
noise is the floor for RMSE. `train_model.py` now defaults to `baseline-v2`,
and the `/predict` test reads the version from the model metadata instead of
hard-coding it.

### 4. Repository cleanup

- **`.venv` and `__pycache__`** are no longer tracked, and `.venv` was purged
  from history (see above). The committed environment pointed at another
  machine's Python and didn't run.
- **`.gitignore`** had `/_pycache_`. It now covers `__pycache__/`, `.venv/`,
  `.env`, `*.db`, `mlruns/`, `.pytest_cache/` and `.ipynb_checkpoints/`.
- **Removed leftovers from an earlier model** (different target):
  `car_sale_speed_model.py`, `ml/`, `hf_data/`, `data/train_set.csv`,
  `data/test_set.csv`, root `mlflow.db`, `model_comparison.csv`,
  `test_predictions.csv`. `ml/train_lasso.py` also wrote into
  `backend/models/`, which could overwrite the model the API loads.
- **Removed duplicates:** the training notebook and MLflow files in
  `Model Training/` (training is `backend/scripts/train_model.py` only), and
  `Datasets/`, an identical copy of `backend/data/`.
- Repository size went from about 250 MB to about 40 MB.

### 5. Configuration and dependencies

- Removed `anthropic` from `backend/requirements.txt`; nothing used it.
- `backend/.env.example`: Gemini model example, database name
  `car_predictor` (matching the dump).
- `backend/.gitignore` no longer lists the tracked `.env.example`.
- `backend/app/llm.py` docstring said Claude; it uses Gemini.
- **Units in explanations.** In a live test Gemini described mileage in
  "miles", but the data is in kilometres. The system prompt in
  `backend/app/llm.py` now gives the units (mileage km, vehicle_age years,
  engine_size cc, from_last_service and turnaround in days) and tells the
  model never to say miles. Three live runs afterwards used km only, and
  `test_explain_runs_tool_and_returns_text` checks the units are in the
  prompt.

### 6. Documentation

- `README.md` was a planning spec that no longer matched the code
  (OpenAI/LangChain, 16 features, random split, notebook training). It now
  describes what is built: Gemini with two tools, 18 features plus
  `Listing_Month`, the time-based split, the new multipliers, current metrics
  and setup steps.
- `backend/README.md`: Gemini instead of Claude, correct tool names
  (`get_similar_vehicles`, `compare_vehicle_predictions`), `car_predictor`
  database, `baseline-v2`, and the `/explain` error codes.

## Verification

- `pytest -q` in `backend/`: 32 passed.
- Dump restored into a fresh PostgreSQL 19 database; every endpoint called
  against it.
- One live `/explain` call with Gemini (`gemini-3.5-flash-lite`): it called
  `get_similar_vehicles`, repeated the Lasso prediction unchanged and called
  the records synthetic.

## Still open

- **Frontend.** Not started. Planned: React (Vite), a vehicle form posting to
  `/predict`, and a results screen with the estimate, metrics, `/explain`,
  `/similar` and `/compare`. The `fronend` branch name has a typo.
- **`Last_Price_Sold`** is a sale price in the data but is used as the asking
  price by the API. Either rename it throughout or keep documenting the
  assumption. Team decision.
