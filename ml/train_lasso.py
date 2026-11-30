"""
Trains the Lasso model that backend/app loads, and writes the metadata file
the API needs next to it.

Same cleaning, features and target as ml/train.py:
    features: vehicle_model ("Make Model"), mileage_km, vehicle_age
    target:   log1p(days_on_market)

If the team already has its own Lasso model, skip this script: save that model
as backend/models/lasso_model.joblib and edit lasso_model.json to match
(see backend/README.md for the contract).

Run from the project root:
    python ml/train_lasso.py
"""
from datetime import datetime, timezone
from pathlib import Path
import json
import sys

import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import Lasso
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

sys.path.insert(0, str(Path(__file__).parent))
from train import DATA, FEATURES, MIN_MODEL_COUNT, load_and_clean  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "backend" / "models"
MODEL_DIR.mkdir(parents=True, exist_ok=True)

ALPHA = 1e-4
SLOW_SALE_DAYS = 7.0  # README says 30, but no car in this data is listed longer than ~13 days


def main():
    df, clean_log = load_and_clean(DATA)
    df = df.sample(frac=1.0, random_state=42)
    cut = int(len(df) * 0.8)
    train, test = df.iloc[:cut], df.iloc[cut:]

    pipe = Pipeline([
        ("prep", ColumnTransformer([
            ("model", OneHotEncoder(handle_unknown="infrequent_if_exist",
                                    min_frequency=MIN_MODEL_COUNT), ["vehicle_model"]),
            ("num", StandardScaler(), ["mileage_km", "vehicle_age"]),
        ])),
        ("reg", Lasso(alpha=ALPHA, max_iter=5000)),
    ])
    pipe.fit(train[FEATURES], train["log_days"])

    pred = np.clip(np.expm1(pipe.predict(test[FEATURES])), 0, None)
    mae = float(mean_absolute_error(test["days_on_market"], pred))

    counts = train["vehicle_model"].value_counts()
    known = sorted(counts[counts >= MIN_MODEL_COUNT].index.tolist())

    joblib.dump(pipe, MODEL_DIR / "lasso_model.joblib")
    meta = {
        "model_name": "lasso_days_on_market",
        "model_version": datetime.now(timezone.utc).strftime("%Y%m%d"),
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "algorithm": f"Lasso(alpha={ALPHA})",
        "features": FEATURES,
        "target_transform": "log1p",
        "test_mae_days": round(mae, 3),
        "slow_sale_threshold_days": SLOW_SALE_DAYS,
        "max_days_in_training_data": float(df["days_on_market"].max()),
        "rows_used": clean_log["rows_after_outliers"],
        "dataset": "KTHESAT/european-used-cars-sold-days-on-market",
        "known_vehicle_models": known,
    }
    (MODEL_DIR / "lasso_model.json").write_text(json.dumps(meta, indent=2))
    print(f"Saved {MODEL_DIR / 'lasso_model.joblib'}")
    print(f"Test MAE: {mae:.3f} days | known models: {len(known)}")


if __name__ == "__main__":
    main()
