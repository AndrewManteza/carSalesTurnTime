# Car Sale Turnaround-Time Predictor

Estimates how many days a used vehicle may take to sell after being listed. The system uses an existing
vehicle dataset, adds synthetic marketplace fields with deterministic
generation functions, trains a **Lasso Regression** model, and exposes
predictions through **FastAPI**. A React frontend displays the
prediction and an LLM provides explanations using two callable tools.

> **Important limitation:** The target variable, `Turnaround_Time`, is
> synthetically generated. The model learns patterns created by the
> synthetic formula; it has not been validated against genuine vehicle
> sale outcomes. 

---

## 1. Scope

### Included

- Two React screens:
  1. Vehicle Prediction
  2. Prediction Results
- Existing source vehicle dataset, copied before synthetic columns are
  generated.
- Synthetic marketplace data generation.
- Lasso Regression training using `Turnaround_Time` as the target.
- MLflow experiment tracking.
- Joblib model artifact for inference.
- FastAPI backend with request validation.
- PostgreSQL storage for generated historical records and prediction
  records.
- LLM integration with exactly two tools:
  - `get_similar_vehicles`
  - `compare_vehicle_predictions`

### Not included

- RAG or vector databases.
- Saved Listings screen or user listing management.
- User authentication.
- Automated SMS/email notifications.
- Live marketplace integrations or real-time market pricing.
- A claim that the synthetic target represents actual completed sales.

Keep the MVP focused on one working end-to-end flow: submit vehicle
details → get a Lasso prediction → retrieve comparisons → generate an
explanation → display results.

---

## 2. Technology stack

---

  Layer                   Technology              Responsibility

---

  Frontend                React                   Vehicle input and
                                                  prediction results

  Backend                 FastAPI                 API endpoints,
                                                  validation, and
                                                  orchestration

  Machine learning        Scikit-learn LassoCV    Train and generate
                                                  turnaround-time
                                                  predictions

  Data processing         Pandas and NumPy        Load, copy, transform,
                                                  and inspect the source
                                                  data

  Database                PostgreSQL              Store generated vehicle
                                                  records and predictions

  Database access         SQLAlchemy              Read and write
                                                  PostgreSQL records

  Experiment tracking     MLflow                  Track training
                                                  parameters, metrics,
                                                  and model artifacts

  Model persistence       Joblib                  Save and load the
                                                  fitted
                                                  preprocessing/model
                                                  pipeline

  LLM                     OpenAI API              Produce plain-language
                                                  explanations

LLM tool orchestration  LangChain tool calling  Let the LLM invoke the
                          (or equivalent function two approved backend
                          calling)                tools
-------------------------------------------------------

**No RAG is used.** The LLM receives structured results from the two
tools and the current prediction. It does not search document chunks or
use a vector database.

---

## 3. Source dataset and generated data

### 3.1 Load the existing dataset

Use the original vehicle dataset that contains the vehicle attributes
required by the project. Do not replace it with the KTHESAT European
used-cars dataset.

Place the source CSV in the project data directory. For example:

```text
data/
└── original_vehicle_dataset.csv
```

Load it:

```python
import pandas as pd

original_df = pd.read_csv("data/original_vehicle_dataset.csv")
print(original_df.shape)
print(original_df.head())
```

Replace the example filename with the actual source dataset filename.

### 3.2 Preserve the original data

The synthetic generation function must create a deep copy:

```python
df = original_df.copy(deep=True)
```

This ensures that the original source DataFrame is not modified. All
generated columns are added to the copy, which becomes the synthetic
marketplace dataset.

### 3.3 Required source columns

The generator expects these six columns to exist in the original
dataset:

- `Vehicle_Model`
- `Mileage`
- `Vehicle_Age`
- `Reported_Issues`
- `Accident_History`
- `Need_Maintenance`

The function should stop with a clear error if any required column is
missing. Before running it, inspect the source dataset's data dictionary
and confirm that the column names and meanings match.

### 3.4 Synthetic generation function

The existing `generate_marketplace_data()` function adds the following
fields to the copied DataFrame:

---

  Generated field         How it is generated     Use

---

  `Date_Added`            Random date between     Used to derive listing
                          January 1, 2024 and     month
                          December 31, 2025

  `Average_Price_Sold`    Estimated from age,     Intermediate value used
                          mileage, reported       by the synthetic
                          issues, accident        pricing/target formula
                          history, and a
                          vehicle-model
                          multiplier, with a
                          small random adjustment

  `Last_Price_Sold`       Generated around        Intermediate value used
                          `Average_Price_Sold`    by the synthetic target
                          using random price      formula; not a model
                          variation               input

  `Turnaround_Time`       Generated from vehicle  **Model target**
                          condition, mileage,
                          simulated price
                          adjustment, and random
                          noise; clipped to
                          1--180 days

`Date_Sold`             `Date_Added` plus       Generated outcome
                          `Turnaround_Time` days  field; not a model
                                                  input
-------------------------------------------------------

The synthetic pricing logic uses the following illustrative assumptions:

1. A base estimated price starts at 35,000.
2. The estimate is reduced by:
   - 1,800 per year of vehicle age;
   - 0.045 per kilometer of mileage;
   - 700 per reported issue;
   - 1,800 per accident-history unit.
3. A model multiplier is applied:
   - Toyota Corolla: 1.00
   - Toyota Camry: 1.15
   - Honda Civic: 1.05
   - Honda Accord: 1.15
   - Hyundai Elantra: 0.90
   - Nissan Sentra: 0.85
   - Other models: 1.00 by default
4. A random adjustment between 0.95 and 1.05 is applied, and the
   estimated average price is floored at 3,000.
5. The simulated final price is generated around that average using
   normally distributed variation, with a minimum of 1,000.

The target is generated using this illustrative formula:

```text
Turnaround_Time =
    15
    + (Vehicle_Age * 1.5)
    + (Reported_Issues * 4)
    + (Accident_History * 5)
    + (Mileage / 15000)
    + (Need_Maintenance * 7)
    + ((Last_Price_Sold / Average_Price_Sold - 1) * 80)
    + random_noise
```

The random noise is sampled from a normal distribution with mean 0 and
standard deviation 7. The result is clipped to the range 1--180 days and
rounded to an integer.

**Interpretation:** The formula intentionally makes older,
higher-mileage, more damaged, or maintenance-needing vehicles tend to
have longer simulated turnaround times. The pricing adjustment and
random noise add variation. These are assumptions built into the
synthetic data---not conclusions learned from real sales.

### 3.5 Generate and save the modified dataset

Call the existing function:

```python
synthetic_df = generate_marketplace_data(
    original_df,
    filename="data/synthetic_marketplace_data.csv",
    seed=42
)
```

The function should:

1. Validate the six required source columns.
2. Create a reproducible random-number generator using the supplied
   seed.
3. Deep-copy the source DataFrame.
4. Add the synthetic marketplace columns.
5. Save the modified copy to CSV.
6. Return the modified DataFrame.

Using the same seed and same input data makes the generated random
values reproducible.

Do not overwrite the original source file.

---

## 4. Model features and target

### 4.1 Target variable

```python
target = "Turnaround_Time"
```

This is the number of simulated days between `Date_Added` and
`Date_Sold`.

### 4.2 Numerical features

The MVP Lasso model uses these numerical input features:

```python
numerical_features = [
    "Mileage",
    "Reported_Issues",
    "Vehicle_Age",
    "Engine_Size",
    "From last service",
    "Service_History",
    "Accident_History",
    "Fuel_Efficiency",
    "Intensity",
    "Need_Maintenance",
    "Listing_Month"
]
```

### 4.3 Categorical features

```python
categorical_features = [
    "Vehicle_Model",
    "Maintenance_History",
    "Fuel_Type",
    "Transmission_Type",
    "Owner_Type",
    "Tire_Condition"
]
```

### 4.4 Derive listing month

The generated `Date_Added` field is not passed directly to the model.
Extract its month:

```python
synthetic_df["Listing_Month"] = (
    pd.to_datetime(synthetic_df["Date_Added"]).dt.month
)
```

This gives the model a simple seasonal input from 1 to 12.

At prediction time, FastAPI should derive `Listing_Month` from the
listing date supplied by the frontend or from the server's current date.
Use the same rule consistently in training and inference.

### 4.5 Excluded fields and leakage prevention

Do not include these fields in `X`:

- `Turnaround_Time`: this is the target (`y`), not an input.
- `Date_Sold`: only known after the simulated sale and directly
  reveals the outcome date.
- `Last_Price_Sold`: generated final selling price, not known when a
  listing is first created.
- `Date_Added`: use the derived `Listing_Month` instead.
- `Average_Price_Sold`: an illustrative generated estimate, not a
  verified market statistic and not part of this baseline input set.

`Need_Maintenance` and `Intensity` may only be used if the dealership
can determine them at the time the vehicle is listed. Do not calculate
them using information that becomes available after the listing.

### 4.6 Build X and y

```python
X = synthetic_df[numerical_features + categorical_features].copy()
y = synthetic_df[target].copy()
```

The order and exact spelling of these feature names must remain
consistent across training, the saved pipeline, FastAPI's Pydantic
schema, and React's request payload.

---

## 5. Train the Lasso Regression model

### Step 1 --- Split the data

Use an 80/20 training/testing split:

```python
from sklearn.model_selection import train_test_split

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42
)
```

- 80% of records are used to train the pipeline.
- 20% are held back for final evaluation.
- `random_state=42` makes the split reproducible.

Because the listing dates are synthetically randomized, this is a
baseline random split. It does not prove that the model will generalize
to future real-world listings.

### Step 2 --- Preprocess numerical features

Lasso is sensitive to the scale of input features. The numerical
pipeline:

1. Fills missing values using the median.
2. Standardizes each feature using `StandardScaler`.

```python
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

numeric_transformer = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="median")),
    ("scaler", StandardScaler())
])
```

### Step 3 --- Preprocess categorical features

The categorical pipeline:

1. Fills missing values using the most frequent category.
2. Converts categories into numerical indicator columns using One-Hot
   Encoding.
3. Ignores categories that were not seen during training.

```python
from sklearn.preprocessing import OneHotEncoder

categorical_transformer = Pipeline(steps=[
    ("imputer", SimpleImputer(strategy="most_frequent")),
    ("encoder", OneHotEncoder(handle_unknown="ignore"))
])
```

### Step 4 --- Combine preprocessing

`ColumnTransformer` applies the numerical and categorical pipelines to
their respective columns:

```python
from sklearn.compose import ColumnTransformer

preprocessor = ColumnTransformer(transformers=[
    ("num", numeric_transformer, numerical_features),
    ("cat", categorical_transformer, categorical_features)
])
```

Keeping preprocessing inside the model pipeline ensures that the same
transformations are applied during training and API inference. The
preprocessing is fitted only on the training split.

### Step 5 --- Train Lasso with cross-validation

Use `LassoCV` to test 50 alpha values between 0.001 and 100, selecting
the value with the best five-fold cross-validation score on the training
data.

```python
import numpy as np
from sklearn.linear_model import LassoCV

lasso_pipeline = Pipeline(steps=[
    ("preprocessor", preprocessor),
    ("lasso", LassoCV(
        alphas=np.logspace(-3, 2, 50),
        cv=5,
        max_iter=20000,
        random_state=42
    ))
])

lasso_pipeline.fit(X_train, y_train)
```

Lasso uses L1 regularization. It can shrink less useful feature
coefficients to zero, which performs feature selection as part of
training.

### Step 6 --- Evaluate the model

Generate predictions for the held-out test set:

```python
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

y_pred = lasso_pipeline.predict(X_test)

mae = mean_absolute_error(y_test, y_pred)
mse = mean_squared_error(y_test, y_pred)
rmse = np.sqrt(mse)
r2 = r2_score(y_test, y_pred)

best_alpha = lasso_pipeline.named_steps["lasso"].alpha_
```

Interpret the metrics:

---

  Metric                              Meaning

---

  MAE                                 Average absolute error in predicted
                                      days

  MSE                                 Average squared prediction error

  RMSE                                Error in days, with larger errors
                                      penalized more heavily

R²                                  Proportion of variation in the
                                      synthetic target explained by the
                                      model
-------------------------------------------

Do not hardcode example metrics in the frontend or LLM prompt. Use the
metrics produced by the actual training run.

### Step 7 --- Track the experiment with MLflow

For the MVP, log:

- Model name and selected alpha.
- Cross-validation fold count.
- Train/test split settings.
- Number of training and test records.
- MAE, MSE, RMSE, and R².
- The fitted pipeline artifact.

This lets the team inspect which model run produced the deployed
artifact and retrieve the actual evaluation metrics for the results
screen.

### Step 8 --- Save the complete pipeline

```python
import joblib

joblib.dump(
    lasso_pipeline,
    "backend/artifacts/lasso_turnaround_pipeline.joblib"
)
```

Save the complete pipeline, not just the Lasso estimator. It contains
the imputers, scaler, encoder, and trained model needed to make
predictions on new vehicle records.

---

## 6. PostgreSQL database

PostgreSQL stores two types of records for this MVP.

### Table 1 --- `historical_vehicles`

Contains the synthetic marketplace dataset generated from the original
vehicle data.

Suggested fields:

- `id`
- Original vehicle attributes used by the model
- `Date_Added`
- `Average_Price_Sold`
- `Last_Price_Sold`
- `Turnaround_Time`
- `Date_Sold`
- `Listing_Month`

The table supports `get_similar_vehicles`. Since the outcomes are
synthetic, describe the returned records as **synthetic historical
examples**, not verified real sold vehicles.

### Table 2 --- `predictions`

Stores predictions created through the application.

Suggested fields:

- `id`
- Submitted vehicle feature values
- `predicted_turnaround_time`
- `model_version`
- `created_at`

This table supports retrieving previous predictions for
`compare_vehicle_predictions`.

### Database workflow

1. Generate the synthetic CSV during the data preparation/training
   stage.
2. Import the generated records into `historical_vehicles`.
3. FastAPI connects to PostgreSQL through SQLAlchemy.
4. The similar-vehicle tool queries `historical_vehicles`.
5. When `/predict` runs, FastAPI saves the input and model prediction
   in `predictions`.
6. The comparison tool retrieves prediction records or accepts multiple
   predictions from the current request.

Do not make the model-training process depend on PostgreSQL. Training
can read the generated CSV; PostgreSQL is used by the running
application.

### Environment variable

Example backend `.env`:

```env
DATABASE_URL=postgresql+psycopg://username:password@localhost:5432/car_predictor
OPENAI_API_KEY=your_api_key
MLFLOW_TRACKING_URI=http://localhost:5000
MODEL_PATH=artifacts/lasso_turnaround_pipeline.joblib
```

Keep credentials in `.env`, add `.env` to `.gitignore`, and never commit
API keys.

---

## 7. FastAPI backend

FastAPI connects React to the model, PostgreSQL, MLflow metrics, and
LLM.

Use Pydantic models to validate incoming data. Reject invalid values
with clear messages---for example, negative mileage, negative vehicle
age, missing required fields, or unsupported values where an allowed
list is defined.

### MVP endpoints

---

  Endpoint                Method                  Purpose

---

  `/predict`              POST                    Validate one vehicle,
                                                  run the Lasso pipeline,
                                                  save the prediction,
                                                  and return the
                                                  predicted days and
                                                  model metrics.

  `/similar`              POST                    Retrieve comparable
                                                  synthetic historical
                                                  vehicle records from
                                                  PostgreSQL.

  `/compare`              POST                    Compare two or more
                                                  existing Lasso
                                                  prediction results.

  `/explain`              POST                    Ask the LLM to explain
                                                  the prediction; the LLM
                                                  may call the two
                                                  approved tools.

`/health`               GET                     Confirm that the API is
                                                  running.
----------------------------------------------------------

### Endpoint details

#### `POST /predict`

**Input:** One vehicle's feature values.

**Backend steps:**

1. Validate the request with Pydantic.
2. Derive `Listing_Month` using the same rule used during training.
3. Create a one-row Pandas DataFrame with the exact training feature
   names.
4. Load the Joblib pipeline (preferably once at application startup).
5. Call `pipeline.predict(input_df)`.
6. Convert the result to a normal Python float and round it for
   display.
7. Save the input and prediction in PostgreSQL.
8. Return the prediction, prediction ID, model version, and actual
   MLflow metrics.

Example response shape:

```json
{
  "prediction_id": 101,
  "predicted_turnaround_days": 38.6,
  "model": "LassoCV",
  "model_version": "baseline-v1",
  "metrics": {
    "mae": 0.0,
    "rmse": 0.0,
    "r2": 0.0
  }
}
```

The metric values above are placeholders showing the response structure.
Replace them with values from the trained model's MLflow run.

#### `POST /similar`

**Input:** Vehicle characteristics and a requested result limit.

**Backend steps:**

1. Validate the vehicle characteristics.
2. Query `historical_vehicles`.
3. Filter or rank records using a simple, documented similarity rule.
4. Return the closest matching records and their synthetic
   `Turnaround_Time`.
5. Do not include the current vehicle itself if it came from the
   historical table.

For a one-week MVP, use straightforward filtering and normalized numeric
distance rather than building a complex recommendation engine.

#### `POST /compare`

**Input:** Two or more prediction IDs, or two or more vehicle records
with predictions already generated by Lasso.

**Backend steps:**

1. Validate that at least two predictions were provided.
2. Retrieve the stored predictions when IDs are supplied.
3. Compare the predicted days.
4. Return the vehicles ordered from shortest to longest predicted
   turnaround time.
5. Include the difference in days between the fastest and slowest
   predicted vehicles.

This endpoint performs the comparison deterministically. The LLM may
explain the result, but it must not calculate or change the predictions.

#### `POST /explain`

**Input:** Prediction ID or prediction result, vehicle information, and
optional comparison context.

**Backend steps:**

1. Retrieve the prediction and model metrics.
2. Build a concise prompt with the vehicle information and the Lasso
   prediction.
3. Give the LLM access to the two tools described in Section 8.
4. Let the LLM call a tool when additional historical context or
   prediction comparison is needed.
5. Return the explanation and any tool-derived context.

#### `GET /health`

Return a simple status response. A more complete health check may also
verify database connectivity and model availability.

---

## 8. LLM integration: exactly two tools

The LLM is an explanation and interpretation layer. Lasso remains
responsible for numerical prediction.

### Tool 1 --- `get_similar_vehicles`

**Purpose:** Retrieve comparable synthetic historical vehicle records
from PostgreSQL.

**Suggested inputs:**

- `Vehicle_Model`
- `Mileage`
- `Vehicle_Age`
- `Engine_Size`
- `Fuel_Type`
- `Transmission_Type`
- `limit`

**How it works:**

1. The LLM receives the current vehicle and its Lasso prediction.
2. It calls `get_similar_vehicles` when comparable examples would help
   explain the result.
3. The tool queries `historical_vehicles`.
4. It ranks or filters records using selected vehicle attributes.
5. It returns matching vehicle details and their synthetic
   `Turnaround_Time`.
6. The LLM summarizes the comparison for the user.

**Example tool result:**

```json
{
  "matches": [
    {
      "Vehicle_Model": "Toyota Corolla",
      "Mileage": 72000,
      "Vehicle_Age": 5,
      "Turnaround_Time": 34
    },
    {
      "Vehicle_Model": "Toyota Corolla",
      "Mileage": 81000,
      "Vehicle_Age": 6,
      "Turnaround_Time": 41
    }
  ]
}
```

These are illustrative values. Actual tool results must come from
PostgreSQL.

### Tool 2 --- `compare_vehicle_predictions`

**Purpose:** Compare predicted turnaround times for two or more
vehicles.

**Suggested inputs:**

- Prediction IDs or vehicle labels.
- Existing Lasso-generated predictions.

**How it works:**

1. The user submits or selects at least two vehicles for comparison.
2. FastAPI generates a Lasso prediction for each vehicle if one does
   not already exist.
3. The tool retrieves the stored prediction values.
4. It returns the vehicles ordered by predicted turnaround time and the
   differences in days.
5. The LLM explains which vehicle is predicted to sell sooner and
   summarizes the difference.

**Important:** This tool compares existing Lasso predictions. It must
never ask the LLM to invent, estimate, or alter a prediction.

### LLM boundaries

The LLM may:

- Explain a prediction in plain language.
- Summarize comparable synthetic historical records.
- Explain differences between existing Lasso predictions.
- State the limitations of the synthetic dataset.

The LLM must not:

- Generate the numerical turnaround prediction.
- Modify the Lasso output.
- Claim synthetic examples are verified real sales.
- Invent historical records or model metrics.
- Treat correlation or model coefficients as proof of causation.

No RAG, embeddings, vector database, document retrieval, or external
market research is required for this MVP.

---

## 9. React frontend

The MVP has two screens only.

### Screen 1 --- Vehicle Prediction

Collect the features required by the trained model.

**Categorical inputs:**

- `Vehicle_Model`
- `Maintenance_History`
- `Fuel_Type`
- `Transmission_Type`
- `Owner_Type`
- `Tire_Condition`

**Numerical inputs:**

- `Mileage`
- `Reported_Issues`
- `Vehicle_Age`
- `Engine_Size`
- `From last service`
- `Service_History`
- `Accident_History`
- `Fuel_Efficiency`
- `Intensity`
- `Need_Maintenance`

The backend derives `Listing_Month` from the listing date/current date.
Do not ask the user to enter `Turnaround_Time`, `Date_Sold`,
`Last_Price_Sold`, or other generated outcome fields.

**Submit action:**

1. React validates required form values.
2. React sends a JSON request to `POST /predict`.
3. FastAPI returns the prediction, prediction ID, and model metrics.
4. React navigates to or updates the Prediction Results screen.

### Screen 2 --- Prediction Results

Display:

- Estimated turnaround time in days.
- Plain-language explanation from the LLM.
- Model performance metrics: MAE, RMSE, and R².
- Similar synthetic historical vehicle examples.
- A comparison view for two or more vehicle predictions.

The results screen can call `/similar` and `/explain` after receiving
the initial `/predict` response. The comparison UI calls `/compare` with
at least two prediction IDs or submitted vehicles.

### Frontend/API consistency

The React form field names must match the FastAPI schema and the model's
training feature names. Use one shared feature definition or carefully
documented schema to prevent mismatches.

---

## 10. End-to-end application flow

1. **Prepare the source data:** Load the existing vehicle dataset and
   inspect its columns.
2. **Generate synthetic marketplace data:** Call
   `generate_marketplace_data()` to copy the source data and add
   generated marketplace dates, prices, and target values.
3. **Prepare model inputs:** Derive `Listing_Month`, select the 16 base
   features plus listing month, and set `Turnaround_Time` as the
   target.
4. **Train Lasso:** Split the data, preprocess numerical and
   categorical fields, and fit `LassoCV`.
5. **Evaluate and track:** Calculate MAE, MSE, RMSE, and R²; log
   parameters, metrics, and artifacts to MLflow.
6. **Export the model:** Save the complete fitted pipeline with Joblib.
7. **Load historical records:** Import the generated dataset into
   PostgreSQL's `historical_vehicles` table.
8. **Start FastAPI:** Load the model artifact, connect to PostgreSQL,
   and expose the API endpoints.
9. **Submit a vehicle:** React sends vehicle inputs to `/predict`.
10. **Generate the prediction:** FastAPI applies the saved pipeline and
    stores the result in `predictions`.
11. **Retrieve context:** The frontend requests similar records and/or
    the LLM calls `get_similar_vehicles`.
12. **Compare predictions:** The comparison endpoint/tool compares two
    or more Lasso outputs.
13. **Explain the result:** The LLM returns an explanation grounded in
    the prediction, metrics, and tool results.
14. **Display results:** React presents the estimate, explanation, model
    metrics, and comparison information.

---

## 11. Suggested project structure

```text
car-sale-turnaround-predictor/
│
├── data/
│   ├── original_vehicle_dataset.csv
│   └── synthetic_marketplace_data.csv
│
├── notebooks/
│   └── lasso_training.ipynb
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routes/
│   │   │   ├── prediction.py
│   │   │   ├── similar.py
│   │   │   ├── comparison.py
│   │   │   └── explanation.py
│   │   ├── schemas/
│   │   │   └── vehicle.py
│   │   ├── services/
│   │   │   ├── prediction_service.py
│   │   │   ├── database_service.py
│   │   │   └── llm_service.py
│   │   ├── tools/
│   │   │   ├── get_similar_vehicles.py
│   │   │   └── compare_vehicle_predictions.py
│   │   └── database/
│   │       ├── connection.py
│   │       └── tables.py
│   ├── artifacts/
│   │   └── lasso_turnaround_pipeline.joblib
│   ├── .env.example
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── pages/
│   │   │   ├── VehiclePrediction.jsx
│   │   │   └── PredictionResults.jsx
│   │   ├── services/
│   │   │   └── api.js
│   │   └── App.jsx
│   └── package.json
│
├── .gitignore
└── README.md
```

---

## 12. Local setup

### Prerequisites

- Python 3.11 or a compatible Python version supported by the selected
  dependencies.
- Node.js and npm.
- PostgreSQL.
- Git.

### Step 1 --- Prepare the source and synthetic dataset

Put the original CSV in `data/`, update the notebook's input path, and
run the synthetic generation function. Confirm that:

- The original DataFrame is unchanged.
- All generated columns exist in the modified DataFrame.
- `Turnaround_Time` has valid positive values.
- The synthetic CSV is saved successfully.

### Step 2 --- Train and export the model

Run the Lasso training notebook from top to bottom. Confirm that it
produces:

- A fitted Lasso pipeline.
- Test metrics.
- An MLflow run.
- `backend/artifacts/lasso_turnaround_pipeline.joblib`.

Do not start backend integration until the artifact can load and make a
test prediction.

### Step 3 --- Configure PostgreSQL

Create a database, for example:

```sql
CREATE DATABASE car_predictor;
```

Set the database URL in `backend/.env`. Create the two tables and import
the synthetic historical records into `historical_vehicles`.

### Step 4 --- Install and start the backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment.

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start FastAPI:

```bash
uvicorn app.main:app --reload
```

Open the interactive API documentation:

```text
http://localhost:8000/docs
```

### Step 5 --- Start MLflow

If using a local MLflow UI:

```bash
mlflow ui
```

Open:

```text
http://localhost:5000
```

The backend must use the same tracking URI as the training run if it
retrieves metrics from that tracking server.

### Step 6 --- Install and start the frontend

```bash
cd frontend
npm install
npm run dev
```

Configure the frontend API base URL to point to the FastAPI server,
typically:

```text
http://localhost:8000
```

Configure CORS in FastAPI to allow the local React development origin.

---

## 13. MVP testing checklist

### Data generation

- [ ] Original dataset loads successfully.
- [ ] Generator validates required columns.
- [ ] Generator creates a deep copy.
- [ ] Synthetic fields are generated.
- [ ] Target values are within 1--180 days.
- [ ] Re-running with the same seed produces the same synthetic
  output.

### Machine learning

- [ ] Feature and target columns are present.
- [ ] Excluded/leakage columns are not in `X`.
- [ ] Training and test split runs.
- [ ] Preprocessing handles missing and unseen categories.
- [ ] LassoCV fits successfully.
- [ ] MAE, MSE, RMSE, and R² are calculated.
- [ ] MLflow logs the run.
- [ ] Joblib artifact loads and predicts a test record.

### Backend and database

- [ ] FastAPI starts successfully.
- [ ] `/health` returns a healthy response.
- [ ] `/predict` accepts a valid vehicle.
- [ ] `/predict` rejects invalid inputs.
- [ ] Prediction records are saved in PostgreSQL.
- [ ] `/similar` returns records from `historical_vehicles`.
- [ ] `/compare` compares at least two Lasso predictions.
- [ ] `/explain` returns an LLM explanation.
- [ ] API errors are clear and do not expose secrets.

### LLM tools

- [ ] `get_similar_vehicles` returns actual database rows.
- [ ] `compare_vehicle_predictions` uses existing Lasso predictions.
- [ ] LLM explanations do not invent metrics or records.
- [ ] LLM never changes the numerical prediction.
- [ ] No RAG or vector database dependency exists.

### Frontend

- [ ] Vehicle form submits all required features.
- [ ] Prediction result is displayed.
- [ ] MAE, RMSE, and R² are displayed from the backend.
- [ ] Similar synthetic historical examples are displayed.
- [ ] Multiple predictions can be compared.
- [ ] Loading and error states are handled.

---

## 14. Known limitations and honest interpretation

1. **Synthetic target:** The model learns the rules and random noise
   used by `generate_marketplace_data()`. A strong R² or low MAE only
   indicates that Lasso approximates this synthetic process on the
   held-out sample.
2. **Not real sales evidence:** `Date_Sold` and `Turnaround_Time` are
   generated. Do not describe the generated examples as verified
   historical sales.
3. **Illustrative prices:** `Average_Price_Sold` and `Last_Price_Sold`
   are generated values, not confirmed market transactions.
4. **Market generalization:** The model has not been validated on real
   dealership listings or actual completed sales.
5. **Feature assumptions:** Confirm that every model feature can
   genuinely be known at listing time.
6. **Similarity quality:** Similarity results are only as meaningful as
   the source attributes and the selected matching rule.
7. **Prediction uncertainty:** The displayed estimate is not a
   guarantee of when a vehicle will sell.

A future version should replace the synthetic target with genuine
listing and sale outcomes, then evaluate the model on a time-based
holdout set.

---

## 15. Final MVP definition

The MVP is complete when a user can:

1. Enter the required vehicle attributes in React.
2. Submit the vehicle to FastAPI.
3. Receive a `Turnaround_Time` estimate from the trained Lasso model.
4. See the model's actual evaluation metrics.
5. Retrieve comparable synthetic historical examples from PostgreSQL.
6. Compare at least two Lasso predictions.
7. Receive an LLM explanation grounded in those results.

**Model:** Lasso Regression (`LassoCV`)
**Target:** `Turnaround_Time`
**Source:** Existing vehicle dataset, augmented by synthetic marketplace
generation functions
**Backend:** FastAPI
**Database:** PostgreSQL
**Experiment tracking:** MLflow
**LLM tools:** `get_similar_vehicles`, `compare_vehicle_predictions`
**RAG:** Not included
