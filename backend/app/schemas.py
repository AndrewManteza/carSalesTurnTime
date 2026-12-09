from datetime import date, datetime
from typing import Literal, get_args, get_origin

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

VehicleModel = Literal["Bus", "Car", "Motorcycle", "SUV", "Truck", "Van"]
FuelType = Literal["Diesel", "Electric", "Petrol"]
Transmission = Literal["Automatic", "Manual"]
MaintenanceHistory = Literal["Poor", "Average", "Good"]
TireCondition = Literal["Worn Out", "Good", "New"]
OwnerType = Literal["First", "Second", "Third"]


class VehicleInput(BaseModel):
    """One vehicle as the frontend sends it. Field names map to training columns
    in app/model_service.py (FIELD_TO_FEATURE)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, json_schema_extra={"example": {
        "vehicle_model": "Car", "mileage": 54000, "vehicle_age": 5, "reported_issues": 2,
        "accident_history": 1, "maintenance_history": "Good", "service_history": 6,
        "from_last_service": 120, "need_maintenance": 0, "fuel_type": "Petrol",
        "transmission_type": "Automatic", "engine_size": 1600, "fuel_efficiency": 15.2,
        "tire_condition": "Good", "owner_type": "First", "average_market_price": 18500,
        "asking_price": 18900, "listing_date": "2026-11-30"}})

    vehicle_model: VehicleModel
    mileage: int = Field(ge=0, le=1_000_000, description="Odometer reading in km")
    vehicle_age: int = Field(ge=0, le=50, description="Age in years")
    reported_issues: int = Field(ge=0, le=50)
    accident_history: int = Field(ge=0, le=50, description="Number of past accidents")
    maintenance_history: MaintenanceHistory
    service_history: int = Field(ge=0, le=100, description="Number of past services")
    from_last_service: int = Field(ge=0, le=5000, description="Days since last service")
    need_maintenance: Literal[0, 1]
    fuel_type: FuelType
    transmission_type: Transmission
    engine_size: int = Field(gt=0, le=10_000, description="Engine size in cc")
    fuel_efficiency: float = Field(gt=0, le=100)
    tire_condition: TireCondition
    owner_type: OwnerType
    average_market_price: float = Field(gt=0, le=10_000_000, description="Average sold price for similar cars")
    asking_price: float = Field(gt=0, le=10_000_000, description="Price the car is listed at")
    listing_date: date | None = Field(default=None, description="Defaults to today; gives Listing_Month")

    @field_validator("listing_date")
    @classmethod
    def not_too_far_ahead(cls, v: date | None) -> date | None:
        if v is not None and (v - date.today()).days > 366:
            raise ValueError("listing_date can't be more than a year in the future")
        return v


class Metrics(BaseModel):
    mae: float
    rmse: float
    r2: float


class PredictResponse(BaseModel):
    prediction_id: int
    predicted_turnaround_days: float
    range_low_days: float | None = None   # null if the model has no prediction interval
    range_high_days: float | None = None
    range_note: str | None = None
    model: str
    model_version: str
    metrics: Metrics
    metrics_source: Literal["mlflow", "model_metadata"]
    listing_month: int
    warnings: list[str] = []


class StoredPredictionResponse(BaseModel):
    prediction_id: int
    created_at: datetime
    vehicle: dict
    predicted_turnaround_days: float
    range_low_days: float | None = None   # null if the model has no prediction interval
    range_high_days: float | None = None
    range_note: str | None = None
    model: str
    model_version: str
    metrics: Metrics
    warnings: list[str] = []


# ---------- /model-info ----------
METRICS_NOTE = "Measured on synthetic data, not real sales."
UNITS = {"mileage": "km", "vehicle_age": "years", "engine_size": "cc",
         "from_last_service": "days", "turnaround": "days"}
# Every VehicleInput field with a fixed list of values, read from its Literal type.
ALLOWED_VALUES = {name: list(get_args(f.annotation)) for name, f in VehicleInput.model_fields.items()
                  if get_origin(f.annotation) is Literal}


class ModelInfoResponse(BaseModel):
    model: str
    model_version: str
    metrics: Metrics
    baseline_metrics: Metrics | None = Field(
        default=None, description="Same test set, predicting the median turnaround of each vehicle_model")
    metrics_note: str = METRICS_NOTE
    allowed_values: dict[str, list[str | int]] = ALLOWED_VALUES
    training_ranges: dict[str, tuple[float, float]] = Field(
        description="[min, max] seen in training. /predict accepts values outside these, with a warning")
    units: dict[str, str] = UNITS


# ---------- /similar ----------
class SimilarCriteria(BaseModel):
    """The fields /similar uses. Extra fields are ignored, so the frontend can
    send the same vehicle object it sent to /predict."""
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    vehicle_model: VehicleModel
    mileage: int = Field(ge=0, le=1_000_000)
    vehicle_age: int = Field(ge=0, le=50)
    reported_issues: int = Field(ge=0, le=50)
    accident_history: int = Field(ge=0, le=50)
    engine_size: int = Field(gt=0, le=10_000)
    fuel_type: FuelType
    transmission_type: Transmission


class SimilarRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehicle: SimilarCriteria
    limit: int = Field(default=5, ge=1, le=50)
    exclude_historical_id: int | None = Field(
        default=None, ge=1, description="historical_vehicles.id of this car, if it came from that table")


class SimilarVehicle(BaseModel):
    historical_id: int
    vehicle_model: str
    mileage: int
    vehicle_age: int
    reported_issues: int
    accident_history: int
    engine_size: int
    fuel_type: str
    transmission_type: str
    last_price_sold: float
    turnaround_time: int
    distance: float


class SimilarResponse(BaseModel):
    count: int
    similarity_rule: str
    results: list[SimilarVehicle]


# ---------- /compare ----------
class PredictionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str | None = Field(default=None, max_length=100)
    predicted_turnaround_days: float = Field(ge=0)
    vehicle: dict | None = None


class CompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prediction_ids: list[int] | None = Field(default=None, description="IDs returned by /predict")
    predictions: list[PredictionResult] | None = Field(default=None, description="Results already produced by /predict")

    @model_validator(mode="after")
    def exactly_one_source(self):
        if (self.prediction_ids is None) == (self.predictions is None):
            raise ValueError("send either prediction_ids or predictions, not both")
        items = self.prediction_ids if self.prediction_ids is not None else self.predictions
        if len(items) < 2:
            raise ValueError("at least two predictions are needed to compare")
        if len(items) > 20:
            raise ValueError("compare at most 20 predictions at a time")
        if self.prediction_ids is not None and len(set(self.prediction_ids)) != len(self.prediction_ids):
            raise ValueError("prediction_ids contains duplicates")
        return self


class ComparedItem(BaseModel):
    rank: int
    prediction_id: int | None
    label: str
    predicted_turnaround_days: float
    days_slower_than_fastest: float
    vehicle: dict | None


class CompareResponse(BaseModel):
    ordered: list[ComparedItem]
    fastest: ComparedItem
    slowest: ComparedItem
    difference_days: float


# ---------- /explain ----------
class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    prediction_id: int = Field(ge=1)
    compare_with_prediction_ids: list[int] | None = Field(
        default=None, max_length=10, description="Other predictions the user wants compared")
    question: str | None = Field(default=None, max_length=500, description="Optional question from the user")


class ToolCallRecord(BaseModel):
    tool: str
    input: dict
    output: dict
    error: str | None = None


class ExplainResponse(BaseModel):
    prediction_id: int
    explanation_id: int
    cached: bool
    predicted_turnaround_days: float
    explanation: str
    tool_calls: list[ToolCallRecord]
    llm_model: str
    prompt_version: str


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    model_loaded: bool
    database_ok: bool
    model_version: str | None = None
    detail: list[str] = []
