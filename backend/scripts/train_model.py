"""
Trains the LassoCV turnaround model on Full_synthetic.csv, logs it to MLflow,
and saves the pipeline + metadata the API loads.

    python scripts/train_model.py                 (from the backend folder)
    mlflow ui --backend-store-uri sqlite:///mlflow.db

Split: time-based on Date_Added. Listings from the last ~20% of dates are the
test set, so the model is scored on cars listed after the ones it learned from.
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sys

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LassoCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
from app.features import (CATEGORIES, FEATURES, MONTH_FEATURE, NUMERIC, ORDINALS,  # noqa: E402
                          TARGET, add_derived_features)

DATA = Path(os.environ.get("TRAIN_CSV", BACKEND / "data" / "Full_synthetic.csv"))
MODEL_DIR = BACKEND / "models"
MODEL_VERSION = os.environ.get("MODEL_VERSION", "baseline-v2")
EXPERIMENT = "car-turnaround-time"
TEST_FRACTION = 0.2


def build_pipeline() -> Pipeline:
    prep = ColumnTransformer([
        ("cat", OneHotEncoder(categories=[CATEGORIES[c] for c in CATEGORIES], drop="first"),
         list(CATEGORIES)),
        ("month", OneHotEncoder(categories=[list(range(1, 13))], drop="first"), [MONTH_FEATURE]),
        ("ord", Pipeline([("enc", OrdinalEncoder(categories=[ORDINALS[c] for c in ORDINALS])),
                          ("scale", StandardScaler())]), list(ORDINALS)),
        ("num", StandardScaler(), NUMERIC),
    ])
    return Pipeline([
        ("prep", prep),
        ("model", LassoCV(cv=5, random_state=42, n_jobs=-1)),
    ])


def main():
    raw = pd.read_csv(DATA)
    df = add_derived_features(raw.dropna().drop_duplicates())
    df = df.sort_values("Date_Added").reset_index(drop=True)
    cut = int(len(df) * (1 - TEST_FRACTION))
    train, test = df.iloc[:cut], df.iloc[cut:]

    tracking = os.environ.get("MLFLOW_TRACKING_URI", f"sqlite:///{(BACKEND / 'mlflow.db').as_posix()}")
    mlflow.set_tracking_uri(tracking)
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        art = Path(os.environ.get("MLFLOW_ARTIFACT_DIR", BACKEND / "mlruns")).resolve()
        mlflow.create_experiment(EXPERIMENT, artifact_location=art.as_uri())
    mlflow.set_experiment(EXPERIMENT)

    with mlflow.start_run(run_name=f"lassocv-{MODEL_VERSION}") as run:
        pipe = build_pipeline().fit(train[FEATURES], train[TARGET])
        pred = pipe.predict(test[FEATURES])
        metrics = {
            "mae": float(mean_absolute_error(test[TARGET], pred)),
            "rmse": float(np.sqrt(mean_squared_error(test[TARGET], pred))),
            "r2": float(r2_score(test[TARGET], pred)),
        }
        alpha = float(pipe.named_steps["model"].alpha_)

        mlflow.log_params({
            "model": "LassoCV", "model_version": MODEL_VERSION, "alpha": alpha,
            "features": ",".join(FEATURES), "split": "time-based on Date_Added",
            "train_rows": len(train), "test_rows": len(test),
            "test_from": str(test["Date_Added"].min()),
        })
        mlflow.log_metrics(metrics)
        mlflow.sklearn.log_model(pipe, name="model", input_example=test[FEATURES].head(3))

        coef = pd.Series(pipe.named_steps["model"].coef_,
                         index=pipe.named_steps["prep"].get_feature_names_out())
        MODEL_DIR.mkdir(exist_ok=True)
        coef_path = MODEL_DIR / "coefficients.csv"
        coef.sort_values().to_csv(coef_path, header=["coef_days"])
        mlflow.log_artifact(str(coef_path))

    numeric_ranges = {c: [float(df[c].min()), float(df[c].max())] for c in NUMERIC}
    meta = {
        "model": "LassoCV",
        "model_version": MODEL_VERSION,
        "mlflow_run_id": run.info.run_id,
        "mlflow_experiment": EXPERIMENT,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "alpha": alpha,
        "features": FEATURES,
        "target": TARGET,
        "metrics": {k: round(v, 4) for k, v in metrics.items()},
        "training_ranges": numeric_ranges,
        "listing_month_rule": "calendar month (1-12) of the listing date",
    }
    joblib.dump(pipe, MODEL_DIR / "lasso_pipeline.joblib")
    (MODEL_DIR / "lasso_pipeline.json").write_text(json.dumps(meta, indent=2))

    print(f"MLflow run {run.info.run_id}")
    print(f"alpha={alpha:.5f}  metrics={ {k: round(v, 3) for k, v in metrics.items()} }")
    print("Non-zero coefficients:")
    print(coef[coef.abs() > 1e-6].sort_values().round(3).to_string())


if __name__ == "__main__":
    main()
