"""Loads the Lasso pipeline once and turns a validated vehicle into a prediction."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path
import json
import logging
import os

import joblib
import pandas as pd

from .features import FEATURES, MONTH_FEATURE, listing_month, price_ratio
from .schemas import VehicleInput

log = logging.getLogger(__name__)

# API field -> training column
FIELD_TO_FEATURE = {
    "vehicle_model": "Vehicle_Model",
    "mileage": "Mileage",
    "vehicle_age": "Vehicle_Age",
    "reported_issues": "Reported_Issues",
    "accident_history": "Accident_History",
    "maintenance_history": "Maintenance_History",
    "service_history": "Service_History",
    "from_last_service": "From last service",
    "need_maintenance": "Need_Maintenance",
    "fuel_type": "Fuel_Type",
    "transmission_type": "Transmission_Type",
    "engine_size": "Engine_Size",
    "fuel_efficiency": "Fuel_Efficiency",
    "tire_condition": "Tire_Condition",
    "owner_type": "Owner_Type",
    "average_market_price": "Average_Price_Sold",
    "asking_price": "Last_Price_Sold",
}


RANGE_NOTE = ("8 in 10 vehicles in the test data sold within this range of the model's estimate; "
              "synthetic data.")


class ModelNotLoadedError(RuntimeError):
    pass


@dataclass
class PredictionOutput:
    days: float
    features: dict
    listing_month: int
    warnings: list[str]


class TurnaroundModel:
    def __init__(self, pipeline, metadata: dict, metrics: dict, metrics_source: str):
        self.pipeline = pipeline
        self.metadata = metadata
        self.metrics = metrics
        self.metrics_source = metrics_source

    @classmethod
    def load(cls, model_path: Path, metadata_path: Path, mlflow_uri: str | None = None) -> "TurnaroundModel":
        if not model_path.exists():
            raise ModelNotLoadedError(f"model file not found: {model_path}")
        if not metadata_path.exists():
            raise ModelNotLoadedError(f"model metadata not found: {metadata_path}")
        pipeline = joblib.load(model_path)
        metadata = json.loads(metadata_path.read_text())
        if metadata.get("features") != FEATURES:
            raise ModelNotLoadedError("model was trained on different features than app/features.py lists")

        metrics, source = metadata["metrics"], "model_metadata"
        run_id = metadata.get("mlflow_run_id")
        if mlflow_uri and run_id:
            try:
                os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
                from mlflow.tracking import MlflowClient
                run_metrics = MlflowClient(tracking_uri=mlflow_uri).get_run(run_id).data.metrics
                metrics = {k: round(float(run_metrics[k]), 4) for k in ("mae", "rmse", "r2")}
                source = "mlflow"
            except Exception as exc:  # MLflow down or run missing: keep the copied metrics
                log.warning("Couldn't read MLflow run %s (%s); using metadata metrics", run_id, exc)
        return cls(pipeline, metadata, metrics, source)

    @property
    def name(self) -> str:
        return self.metadata.get("model", "LassoCV")

    @property
    def version(self) -> str:
        return self.metadata.get("model_version", "unknown")

    @property
    def run_id(self) -> str | None:
        return self.metadata.get("mlflow_run_id")

    @property
    def training_ranges_by_field(self) -> dict:
        """Training ranges under the API's field names. Price_Ratio has no API field, so it's left out."""
        ranges = self.metadata.get("training_ranges", {})
        return {field: ranges[col] for field, col in FIELD_TO_FEATURE.items() if col in ranges}

    def build_features(self, vehicle: VehicleInput) -> tuple[dict, int]:
        row = {FIELD_TO_FEATURE[k]: v for k, v in vehicle.model_dump().items() if k in FIELD_TO_FEATURE}
        month = listing_month(vehicle.listing_date or date.today())
        row["Price_Ratio"] = price_ratio(vehicle.asking_price, vehicle.average_market_price)
        row[MONTH_FEATURE] = month
        return {f: row[f] for f in FEATURES}, month

    def out_of_range_warnings(self, row: dict) -> list[str]:
        out = []
        for col, (lo, hi) in self.metadata.get("training_ranges", {}).items():
            v = row.get(col)
            if v is not None and not lo <= v <= hi:
                out.append(f"{col}={v:g} is outside the training range {lo:g}-{hi:g}; treat the estimate with care")
        return out

    def range_for(self, days: float) -> dict:
        """Range fields for an estimate, from the model's errors on the test set.
        Empty for a model trained before baseline-v3, which has no interval."""
        interval = self.metadata.get("prediction_interval")
        if not interval:
            return {}
        return {"range_low_days": round(max(1.0, days + interval["low_offset"]), 1),
                "range_high_days": round(days + interval["high_offset"], 1),
                "range_note": RANGE_NOTE}

    def predict(self, vehicle: VehicleInput) -> PredictionOutput:
        row, month = self.build_features(vehicle)
        input_df = pd.DataFrame([row], columns=FEATURES)
        days = float(self.pipeline.predict(input_df)[0])
        warnings = self.out_of_range_warnings(row)
        if days < 1:
            warnings.append("model output was below 1 day and has been raised to 1")
            days = 1.0
        return PredictionOutput(days=round(days, 1), features=row, listing_month=month, warnings=warnings)
