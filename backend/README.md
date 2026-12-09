# Backend: Car Sale Turn-Time Predictor

FastAPI service that connects the React frontend to the Lasso model, PostgreSQL, MLflow metrics and Gemini.

## Setup

From the `backend` folder:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` and set your PostgreSQL password and your Gemini API key (`GEMINI_API_KEY`). Create the database once (`createdb -U postgres car_predictor`, or in pgAdmin), then:

```
python scripts/train_model.py        # trains LassoCV, logs to MLflow, writes models/
python scripts/load_historical.py    # creates tables, loads data/Full_synthetic.csv
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs to try every endpoint. `mlflow ui --backend-store-uri sqlite:///mlflow.db` shows the training run.

Without `DATABASE_URL` the API uses a local SQLite file (`local.db`), which is handy for a quick try but isn't the project database.

The browser may only call the API from the addresses in `CORS_ORIGINS` (comma-separated, set in `.env`). The default is ports 5173 and 3000 on both `localhost` and `127.0.0.1`. Setting it replaces the default, so when you add the deployed frontend's URL, keep the local ones you still need.

Run the tests with `pytest`. They use a temporary SQLite database and a fake LLM, so they need no Postgres password or API key. GitHub Actions (`.github/workflows/ci.yml`) runs them, plus `ruff check app tests scripts`, on every pull request and on pushes to `main`.

## The model

`scripts/train_model.py` trains a `LassoCV` pipeline on `data/Full_synthetic.csv` and saves `models/lasso_pipeline.joblib` plus `models/lasso_pipeline.json` (feature list, MLflow run ID, metrics, prediction interval, training ranges). The split is time-based on `Date_Added`: the newest 20% of listings are the test set.

Results for `baseline-v3` on the test set: MAE 5.60 days, RMSE 7.03, R² 0.76. Predicting the median turnaround of each vehicle type gives MAE 11.65, RMSE 14.42 and R² 0.00; that baseline is its own MLflow run, `median-baseline`. The synthetic generator adds random noise with a standard deviation of 7 days, so an RMSE around 7 is close to the best any model can do on this data.

80% of the test errors fall between -8.85 and +9.22 days (10th and 90th percentile). `/predict` adds those two offsets to the estimate to get its range. `models/residuals.png` plots the errors.

The metadata also has `slow_sale_threshold_days` (55, the 75th percentile of turnaround in the training set). The API doesn't use it until the team agrees on it.

Features (exact training names, in `app/features.py`): Vehicle_Model, Fuel_Type, Transmission_Type, Maintenance_History, Tire_Condition, Owner_Type, Mileage, Reported_Issues, Vehicle_Age, Engine_Size, From last service, Service_History, Accident_History, Fuel_Efficiency, Need_Maintenance, Average_Price_Sold, Last_Price_Sold, Price_Ratio, Listing_Month.

Two features are derived, in `app/features.py`, which both training and the API import:

- `Listing_Month` is the calendar month (1-12) of the listing date. Training uses `Date_Added`; the API uses `listing_date`, or today if it's not sent.
- `Price_Ratio` is asking price divided by the average market price.

Left out: `Intensity` (it's Mileage / Vehicle_Age), `Date_Sold` (only known after the sale), and `Date_Added` itself (replaced by Listing_Month).

`Last_Price_Sold` in the data is the price the car sold for. The API takes it as `asking_price`, the price the seller lists the car at, since that's what's known before the sale.

## Endpoints

### POST /predict

Validates one vehicle, runs the pipeline, saves the input and result in `predictions`, and returns:

```json
{
  "prediction_id": 1,
  "predicted_turnaround_days": 41.0,
  "range_low_days": 32.1,
  "range_high_days": 50.2,
  "range_note": "8 in 10 vehicles in the test data sold within this range of the model's estimate; synthetic data.",
  "model": "LassoCV",
  "model_version": "baseline-v3",
  "metrics": {"mae": 5.5951, "rmse": 7.0347, "r2": 0.7616},
  "metrics_source": "mlflow",
  "listing_month": 11,
  "warnings": []
}
```

Metrics are read from the MLflow run at startup. If MLflow can't be reached, the API uses the same numbers copied into the metadata file, and `metrics_source` says `model_metadata`.

`range_low_days` is never below 1. The three range fields are `null` if the loaded model has no prediction interval (anything before `baseline-v3`).

`warnings` lists inputs outside the range the model was trained on (for example mileage over 80,000 km).

Request body (see `/docs` for the full schema):

| Field | Rule |
|---|---|
| vehicle_model | Bus, Car, Motorcycle, SUV, Truck or Van |
| mileage | integer, 0 to 1,000,000 |
| vehicle_age | integer, 0 to 50 |
| reported_issues, accident_history | integer, 0 to 50 |
| maintenance_history | Poor, Average or Good |
| service_history | integer, 0 to 100 |
| from_last_service | days, 0 to 5000 |
| need_maintenance | 0 or 1 |
| fuel_type | Diesel, Electric or Petrol |
| transmission_type | Automatic or Manual |
| engine_size | cc, above 0 |
| fuel_efficiency | above 0 |
| tire_condition | Worn Out, Good or New |
| owner_type | First, Second or Third |
| average_market_price, asking_price | above 0 |
| listing_date | optional, YYYY-MM-DD, at most a year ahead |

Unknown fields are rejected. Every validation error comes back as 422:

```json
{"error": "invalid_input", "details": [{"field": "mileage", "message": "Input should be greater than or equal to 0"}]}
```

### GET /predictions/{id}

Returns a stored prediction, so the Results page can be rebuilt without browser storage: `prediction_id`, `created_at` (UTC), `vehicle` (the body sent to `/predict`), `predicted_turnaround_days`, the three range fields, `model`, `model_version`, `metrics` and `warnings`. An unknown ID gives 404 `not_found`.

Warnings aren't stored. The out-of-range ones are rebuilt from the saved model input, but the "raised to 1" warning from `/predict` isn't. If an older model version made the prediction, the range is `null` and a warning says the metrics belong to the current model.

### GET /model-info

What the form and Results page need to know about the model, so the frontend doesn't hard-code it:

```json
{
  "model": "LassoCV",
  "model_version": "baseline-v3",
  "metrics": {"mae": 5.5951, "rmse": 7.0347, "r2": 0.7616},
  "baseline_metrics": {"mae": 11.651, "rmse": 14.4209, "r2": -0.0018},
  "metrics_note": "Measured on synthetic data, not real sales.",
  "allowed_values": {"vehicle_model": ["Bus", "Car", "..."], "fuel_type": ["Diesel", "Electric", "Petrol"], "...": []},
  "training_ranges": {"mileage": [30001.0, 80000.0], "engine_size": [800.0, 2500.0], "...": []},
  "units": {"mileage": "km", "vehicle_age": "years", "engine_size": "cc", "from_last_service": "days", "turnaround": "days"}
}
```

`allowed_values` and `training_ranges` use the `/predict` field names. Use the ranges as hints, not hard limits: `/predict` accepts values outside them and adds a warning. Returns 503 `model_unavailable` if the model didn't load.

### POST /similar

```json
{"vehicle": { ...same object as /predict... }, "limit": 5, "exclude_historical_id": null}
```

Returns the closest rows from `historical_vehicles` with their `turnaround_time`. The rule (also returned as `similarity_rule`):

1. Same `vehicle_model` only.
2. Candidates are limited to age within 2 years and mileage within 15,000 km. If that gives fewer than `limit` rows, it widens to 5 years / 40,000 km, then to all cars of that model.
3. Distance is the square root of the sum of squared differences in mileage, vehicle_age, reported_issues, accident_history and engine_size, each divided by its range (max - min) in the training data. A different fuel type adds 0.25 and a different transmission adds 0.25.
4. Lowest distance first. `exclude_historical_id` leaves out the car itself when it came from the historical table.

### POST /compare

Either stored predictions:

```json
{"prediction_ids": [12, 15, 18]}
```

or results already returned by `/predict`:

```json
{"predictions": [{"label": "Blue Civic", "predicted_turnaround_days": 41.0}, {"label": "Van", "predicted_turnaround_days": 55.2}]}
```

Needs at least two (at most 20). Returns them ordered fastest first, with `days_slower_than_fastest` for each and `difference_days` between the fastest and slowest. The comparison is plain code; the LLM never does it.

### POST /explain

```json
{"prediction_id": 12, "compare_with_prediction_ids": [15], "question": "Why is it so slow?"}
```

Loads the stored prediction and metrics and asks Gemini (`gemini-3.5-flash-lite` by default, change with `LLM_MODEL`) to explain it. Gemini can call two tools, through function calling; the backend runs them and sends back the result:

- `get_similar_vehicles(limit)` runs the `/similar` logic for this prediction's vehicle.
- `compare_vehicle_predictions(prediction_ids)` runs the `/compare` logic. It only accepts the prediction being explained and the IDs in `compare_with_prediction_ids`.

The response has the explanation and every tool call with its input and output, so the frontend can show the comparable cars. The system prompt tells the model not to change or recalculate the prediction. The tool loop stops after `LLM_MAX_TOOL_ROUNDS` rounds (default 4).

Errors: 404 for an unknown prediction ID, 422 `llm_refused` if Gemini blocks the request for safety reasons, 503 `llm_unavailable` if the API key is missing, Gemini can't be reached, or the tool-round limit is hit.

### GET /health

```json
{"status": "ok", "model_loaded": true, "database_ok": true, "model_version": "baseline-v3", "detail": []}
```

`status` is `degraded` if the model didn't load or the database is down, with the reason in `detail`.

## Files

```
app/
  main.py           endpoints, error handling, startup
  schemas.py        Pydantic request/response models and allowed values
  features.py       feature names and derivation rules shared with training
  model_service.py  loads the pipeline, builds the one-row DataFrame, predicts
  services.py       similarity search and comparison (used by endpoints and LLM tools)
  llm.py            /explain prompt, Gemini tools and tool loop
  db.py             tables: historical_vehicles, predictions
  config.py         settings from .env
scripts/
  train_model.py    trains and logs the model
  load_historical.py loads the CSV into the database
tests/              49 tests
```
