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
import matplotlib
import matplotlib.pyplot as plt
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LassoCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

matplotlib.use("Agg")  # only writes files, so no display is needed

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
from app.features import (CATEGORIES, FEATURES, MONTH_FEATURE, NUMERIC, ORDINALS,  # noqa: E402
                          TARGET, add_derived_features)

DATA = Path(os.environ.get("TRAIN_CSV", BACKEND / "data" / "Full_synthetic.csv"))
MODEL_DIR = BACKEND / "models"
MODEL_VERSION = os.environ.get("MODEL_VERSION", "baseline-v3")
EXPERIMENT = "car-turnaround-time"
TEST_FRACTION = 0.2
INTERVAL_PERCENTILES = (10, 90)  # the middle 80% of test errors
SLOW_SALE_PERCENTILE = 75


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


def evaluate(actual, pred) -> dict:
    return {
        "mae": float(mean_absolute_error(actual, pred)),
        "rmse": float(np.sqrt(mean_squared_error(actual, pred))),
        "r2": float(r2_score(actual, pred)),
    }


def median_baseline(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    """Predicts each test row with the median turnaround of its Vehicle_Model in the training set."""
    medians = train.groupby("Vehicle_Model")[TARGET].median()
    return test["Vehicle_Model"].map(medians).to_numpy()


def plot_residuals(pred, residuals, low: float, high: float, path: Path) -> None:
    blue, ink, muted, grid = "#2a78d6", "#1f1f1e", "#6b6a66", "#e4e3df"
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.8), layout="constrained")

    left.scatter(pred, residuals, s=6, alpha=0.15, color=blue, linewidths=0, rasterized=True)
    left.set(title="Residuals against predictions", xlabel="Predicted turnaround (days)",
             ylabel="Actual - predicted (days)")
    left.axhline(0, color=ink, linewidth=1)
    for offset in (low, high):
        left.axhline(offset, color=ink, linewidth=1, linestyle="--")

    right.hist(residuals, bins=60, color=blue, edgecolor="white", linewidth=0.5)
    right.set(title="Distribution of residuals", xlabel="Actual - predicted (days)", ylabel="Test vehicles")
    right.margins(y=0.15)
    for offset, side in ((low, "right"), (high, "left")):
        right.axvline(offset, color=ink, linewidth=1, linestyle="--")
        right.annotate(f"{offset:+.1f} days", (offset, 0.95), xycoords=("data", "axes fraction"),
                       xytext=(-6 if side == "right" else 6, 0), textcoords="offset points", ha=side, color=ink)

    for ax in (left, right):
        ax.grid(axis="y", color=grid, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(grid)
        ax.tick_params(colors=muted)
    fig.suptitle(f"{MODEL_VERSION} on the synthetic test set (dashed: middle 80% of errors)", color=ink)
    fig.savefig(path, dpi=130)
    plt.close(fig)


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

    with mlflow.start_run(run_name="median-baseline"):
        baseline_metrics = evaluate(test[TARGET], median_baseline(train, test))
        mlflow.log_params({
            "model": "median Turnaround_Time per Vehicle_Model", "split": "time-based on Date_Added",
            "train_rows": len(train), "test_rows": len(test),
        })
        mlflow.log_metrics(baseline_metrics)

    with mlflow.start_run(run_name=f"lassocv-{MODEL_VERSION}") as run:
        pipe = build_pipeline().fit(train[FEATURES], train[TARGET])
        pred = pipe.predict(test[FEATURES])
        metrics = evaluate(test[TARGET], pred)
        residuals = test[TARGET].to_numpy() - pred
        low, high = (float(v) for v in np.percentile(residuals, INTERVAL_PERCENTILES))
        alpha = float(pipe.named_steps["model"].alpha_)

        mlflow.log_params({
            "model": "LassoCV", "model_version": MODEL_VERSION, "alpha": alpha,
            "features": ",".join(FEATURES), "split": "time-based on Date_Added",
            "train_rows": len(train), "test_rows": len(test),
            "test_from": str(test["Date_Added"].min()),
        })
        mlflow.log_metrics({**metrics, "interval_low_offset": low, "interval_high_offset": high})
        mlflow.sklearn.log_model(pipe, name="model", input_example=test[FEATURES].head(3))

        coef = pd.Series(pipe.named_steps["model"].coef_,
                         index=pipe.named_steps["prep"].get_feature_names_out())
        MODEL_DIR.mkdir(exist_ok=True)
        coef_path = MODEL_DIR / "coefficients.csv"
        coef.sort_values().to_csv(coef_path, header=["coef_days"])
        mlflow.log_artifact(str(coef_path))
        plot_path = MODEL_DIR / "residuals.png"
        plot_residuals(pred, residuals, low, high, plot_path)
        mlflow.log_artifact(str(plot_path))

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
        "baseline_metrics": {k: round(v, 4) for k, v in baseline_metrics.items()},
        "prediction_interval": {
            "low_offset": round(low, 2), "high_offset": round(high, 2),
            "coverage": (INTERVAL_PERCENTILES[1] - INTERVAL_PERCENTILES[0]) / 100,
        },
        # Not used by the API yet: the team hasn't agreed on what counts as a slow sale.
        "slow_sale_threshold_days": float(np.percentile(train[TARGET], SLOW_SALE_PERCENTILE)),
        "training_ranges": numeric_ranges,
        "listing_month_rule": "calendar month (1-12) of the listing date",
    }
    joblib.dump(pipe, MODEL_DIR / "lasso_pipeline.joblib")
    (MODEL_DIR / "lasso_pipeline.json").write_text(json.dumps(meta, indent=2))

    print(f"MLflow run {run.info.run_id}")
    print(f"alpha={alpha:.5f}  metrics={ {k: round(v, 3) for k, v in metrics.items()} }")
    print(f"median baseline metrics={ {k: round(v, 3) for k, v in baseline_metrics.items()} }")
    print(f"80% of test errors are between {low:+.2f} and {high:+.2f} days")
    print("Non-zero coefficients:")
    print(coef[coef.abs() > 1e-6].sort_values().round(3).to_string())


if __name__ == "__main__":
    main()
