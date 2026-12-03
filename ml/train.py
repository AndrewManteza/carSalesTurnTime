"""
Car Sale Turn-Time Predictor: baseline + linear regression (README section 3.1).

Data: KTHESAT/european-used-cars-sold-days-on-market (Hugging Face, CC BY-NC-SA 4.0)
Target: days_on_market, trained on log1p(days) because it's skewed.
Features: vehicle model (make + model), mileage_km, vehicle age.
Baseline: median days_on_market per vehicle model in the training set.
Split: time-based on first_seen_at (oldest 80% train, newest 20% test).
       A random split is also run, because the time split is distorted by the
       short scrape window (see the note printed at the end).
Tracking: MLflow (local sqlite store, experiment "car-turn-time").

Run from the project root:
    python ml/train.py
    mlflow ui --backend-store-uri sqlite:///mlflow.db
"""
from pathlib import Path
import json
import os

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, median_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "hf_data" / "train.parquet"
OUT = ROOT / "ml" / "outputs"
OUT.mkdir(parents=True, exist_ok=True)

SLOW_SALE_THRESHOLDS = [3, 5, 7, 30]  # days; README proposes 30, data tops out near 20
MIN_MODEL_COUNT = 50                  # rarer models are grouped as "other"
FEATURES = ["vehicle_model", "mileage_km", "vehicle_age"]


# ---------- data preparation ----------
def load_and_clean(path: Path) -> tuple[pd.DataFrame, dict]:
    raw = pd.read_parquet(path)
    log = {"rows_raw": len(raw)}

    df = raw[["make", "model", "mileage_km", "reg_year", "price_eur",
              "days_on_market", "first_seen_at"]].copy()

    df = df.dropna()
    log["rows_after_missing"] = len(df)

    df = df.drop_duplicates()
    log["rows_after_duplicates"] = len(df)

    df["first_seen_at"] = pd.to_datetime(df["first_seen_at"])
    df["vehicle_model"] = (df["make"].str.strip() + " " + df["model"].str.strip()).str.strip()
    df["vehicle_age"] = df["first_seen_at"].dt.year - df["reg_year"]

    # extreme outliers
    df = df[(df["mileage_km"] > 0) & (df["mileage_km"] <= 500_000)]
    df = df[(df["vehicle_age"] >= 0) & (df["vehicle_age"] <= 30)]
    df = df[(df["price_eur"] >= 500) & (df["price_eur"] <= 500_000)]
    df = df[df["days_on_market"] <= df["days_on_market"].quantile(0.995)]
    log["rows_after_outliers"] = len(df)

    df["log_days"] = np.log1p(df["days_on_market"])
    return df.reset_index(drop=True), log


def time_split(df: pd.DataFrame, test_frac: float = 0.2):
    df = df.sort_values("first_seen_at")
    cut = int(len(df) * (1 - test_frac))
    return df.iloc[:cut], df.iloc[cut:]


# ---------- models ----------
class MedianPerModelBaseline:
    """Predicts the training-set median days_on_market for each vehicle model."""

    def fit(self, X: pd.DataFrame, y_days: pd.Series):
        self.medians_ = y_days.groupby(X["vehicle_model"]).median()
        self.global_ = float(y_days.median())
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return X["vehicle_model"].map(self.medians_).fillna(self.global_).to_numpy()


def build_linear_model() -> Pipeline:
    prep = ColumnTransformer([
        ("model", OneHotEncoder(handle_unknown="infrequent_if_exist",
                                min_frequency=MIN_MODEL_COUNT), ["vehicle_model"]),
        ("num", StandardScaler(), ["mileage_km", "vehicle_age"]),
    ])
    return Pipeline([("prep", prep), ("reg", LinearRegression())])


# ---------- evaluation ----------
def metrics(y_true: np.ndarray, y_pred: np.ndarray, prefix: str) -> dict:
    y_pred = np.clip(y_pred, 0, None)
    m = {
        f"{prefix}_MAE_days": mean_absolute_error(y_true, y_pred),
        f"{prefix}_MedAE_days": median_absolute_error(y_true, y_pred),
        f"{prefix}_R2_days": r2_score(y_true, y_pred),
    }
    for t in SLOW_SALE_THRESHOLDS:
        m[f"{prefix}_flag_rate_gt{t}d"] = float((y_pred > t).mean())
    return m


def slow_sale_report(y_true, y_pred, threshold) -> dict:
    actual, flagged = y_true > threshold, y_pred > threshold
    tp = int((actual & flagged).sum())
    return {
        "threshold_days": threshold,
        "actual_slow_share": float(actual.mean()),
        "flagged_share": float(flagged.mean()),
        "precision": tp / flagged.sum() if flagged.sum() else None,
        "recall": tp / actual.sum() if actual.sum() else None,
    }


def residual_plots(y_true, y_pred, title: str, path: Path):
    resid = y_true - y_pred
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
    idx = np.random.default_rng(0).choice(len(y_true), min(20_000, len(y_true)), replace=False)

    ax[0].scatter(y_pred[idx], resid[idx], s=3, alpha=0.25)
    ax[0].axhline(0, color="k", lw=1)
    ax[0].set(xlabel="Predicted days", ylabel="Actual - predicted (days)", title="Residuals vs predicted")

    ax[1].hist(resid, bins=80)
    ax[1].set(xlabel="Residual (days)", ylabel="Count", title="Residual distribution")

    bins = [-0.01, 0, 1, 3, 5, 7, 10, 25]
    bucket = pd.cut(y_true, bins, labels=["0", "0-1", "1-3", "3-5", "5-7", "7-10", "10+"])
    pd.Series(np.abs(resid)).groupby(bucket, observed=True).mean().plot.bar(ax=ax[2])
    ax[2].set(xlabel="Actual days on market", ylabel="MAE (days)", title="Error by actual sale time")

    fig.suptitle(title)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


# ---------- one experiment ----------
def run_split(split_name: str, train: pd.DataFrame, test: pd.DataFrame, clean_log: dict) -> dict:
    X_tr, X_te = train[FEATURES], test[FEATURES]
    y_tr_days, y_te_days = train["days_on_market"], test["days_on_market"].to_numpy()
    results = {}

    common = {"split": split_name, "train_rows": len(train), "test_rows": len(test),
              "train_first_seen_max": str(train["first_seen_at"].max()),
              "test_first_seen_min": str(test["first_seen_at"].min()), **clean_log}

    # baseline
    with mlflow.start_run(run_name=f"baseline_median_per_model__{split_name}"):
        mlflow.log_params({**common, "model_type": "median_per_model"})
        base = MedianPerModelBaseline().fit(X_tr, y_tr_days)
        pred = base.predict(X_te)
        m = metrics(y_te_days, pred, "test")
        mlflow.log_metrics(m)
        p = OUT / f"residuals_baseline_{split_name}.png"
        residual_plots(y_te_days, pred, f"Baseline (median per model), {split_name} split", p)
        mlflow.log_artifact(str(p))
        results["baseline"] = m

    # linear regression on log1p(days)
    with mlflow.start_run(run_name=f"linear_regression__{split_name}"):
        mlflow.log_params({**common, "model_type": "linear_regression", "target": "log1p(days_on_market)",
                           "features": ",".join(FEATURES), "min_model_count": MIN_MODEL_COUNT})
        lr = build_linear_model().fit(X_tr, train["log_days"])
        pred = np.expm1(lr.predict(X_te))
        m = metrics(y_te_days, pred, "test")
        mlflow.log_metrics(m)
        p = OUT / f"residuals_linreg_{split_name}.png"
        residual_plots(y_te_days, np.clip(pred, 0, None), f"Linear regression, {split_name} split", p)
        mlflow.log_artifact(str(p))

        slow = [slow_sale_report(y_te_days, pred, t) for t in SLOW_SALE_THRESHOLDS]
        sp = OUT / f"slow_sale_{split_name}.json"
        sp.write_text(json.dumps(slow, indent=2))
        mlflow.log_artifact(str(sp))

        coef = pd.Series(lr.named_steps["reg"].coef_, index=lr.named_steps["prep"].get_feature_names_out())
        cp = OUT / f"coefficients_{split_name}.csv"
        coef.sort_values().to_csv(cp, header=["coef_log_days"])
        mlflow.log_artifact(str(cp))
        mlflow.sklearn.log_model(lr, name="model", input_example=X_te.head(5))

        results["linear_regression"] = m
        results["slow_sale"] = slow
        results["model"] = lr
        results["coef"] = coef
    return results


def main():
    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
    # Artifacts go to ./mlruns unless MLFLOW_ARTIFACT_DIR is set (useful on Windows
    # when the project path is long enough to hit the 260-character path limit).
    art_dir = Path(os.environ.get("MLFLOW_ARTIFACT_DIR", ROOT / "mlruns")).resolve()
    if mlflow.get_experiment_by_name("car-turn-time") is None:
        mlflow.create_experiment("car-turn-time", artifact_location=art_dir.as_uri())
    mlflow.set_experiment("car-turn-time")

    df, clean_log = load_and_clean(DATA)
    print("Cleaning:", clean_log)

    tr, te = time_split(df)
    time_res = run_split("time", tr, te, clean_log)

    tr_r, te_r = train_test_split(df, test_size=0.2, random_state=42)
    rand_res = run_split("random", tr_r, te_r, clean_log)

    # The time-split model is the one the README specifies; save it for the API.
    joblib.dump(time_res["model"], OUT / "linreg_time_split.joblib")
    joblib.dump(rand_res["model"], OUT / "linreg_random_split.joblib")

    rows = []
    for split, res in (("time", time_res), ("random", rand_res)):
        for name in ("baseline", "linear_regression"):
            m = res[name]
            rows.append({"split": split, "model": name, "MAE_days": m["test_MAE_days"],
                         "MedAE_days": m["test_MedAE_days"], "R2_days": m["test_R2_days"],
                         "flag_rate_gt7d": m["test_flag_rate_gt7d"]})
    summary = pd.DataFrame(rows).round(3)
    summary.to_csv(OUT / "summary.csv", index=False)
    print("\n", summary.to_string(index=False))

    c = rand_res["coef"]
    print("\nNumeric coefficients (random split, per 1 std, on log1p(days)):")
    print(c[c.index.str.startswith("num__")].round(4).to_string())
    print("\nSlow-sale flag, random split:")
    print(pd.DataFrame(rand_res["slow_sale"]).round(3).to_string(index=False))

    win = df.groupby(df["first_seen_at"].dt.date)["days_on_market"].agg(["size", "mean"]).round(2)
    win.to_csv(OUT / "days_by_first_seen_date.csv")
    print("\nScrape window:", df["first_seen_at"].min(), "to", df["first_seen_at"].max(),
          "| max days_on_market:", df["days_on_market"].max())


if __name__ == "__main__":
    main()
