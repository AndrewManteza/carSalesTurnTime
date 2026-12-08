"""
Deterministic logic behind /similar and /compare. The LLM tools in llm.py call
these same functions, so the LLM never calculates or changes a number itself.
"""
import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import HistoricalVehicle, Prediction
from .schemas import ComparedItem, CompareResponse, SimilarCriteria, SimilarVehicle

# Numeric features used for distance, and the fallback scale for each
# (max - min in Full_synthetic.csv). The model metadata overrides these.
DISTANCE_FIELDS = {
    "mileage": ("Mileage", 50_000.0),
    "vehicle_age": ("Vehicle_Age", 9.0),
    "reported_issues": ("Reported_Issues", 5.0),
    "accident_history": ("Accident_History", 3.0),
    "engine_size": ("Engine_Size", 1_700.0),
}
CATEGORY_PENALTY = 0.25
# Candidate windows, tried in order until there are enough matches.
WINDOWS = [(2, 15_000), (5, 40_000), (None, None)]

SIMILARITY_RULE = (
    "Same vehicle_model only. Candidates are first limited to vehicle_age within 2 years and "
    "mileage within 15,000 km, widened to 5 years / 40,000 km and then to all of that model if "
    "there are too few. Distance = sqrt(sum(((x - x0) / range)^2)) over mileage, vehicle_age, "
    "reported_issues, accident_history and engine_size, where range is max - min in the training "
    "data, plus 0.25 for a different fuel_type and 0.25 for a different transmission_type. "
    "Lowest distance first."
)


class NotFoundError(LookupError):
    pass


def _scales(training_ranges: dict | None) -> dict:
    scales = {}
    for field, (feature, fallback) in DISTANCE_FIELDS.items():
        lo_hi = (training_ranges or {}).get(feature)
        span = (lo_hi[1] - lo_hi[0]) if lo_hi else fallback
        scales[field] = span if span > 0 else fallback
    return scales


def find_similar(db: Session, criteria: SimilarCriteria, limit: int,
                 exclude_id: int | None = None, training_ranges: dict | None = None) -> list[SimilarVehicle]:
    scales = _scales(training_ranges)
    candidates: list[HistoricalVehicle] = []
    for age_window, mileage_window in WINDOWS:
        q = select(HistoricalVehicle).where(HistoricalVehicle.vehicle_model == criteria.vehicle_model)
        if age_window is not None:
            q = q.where(
                HistoricalVehicle.vehicle_age.between(criteria.vehicle_age - age_window, criteria.vehicle_age + age_window),
                HistoricalVehicle.mileage.between(criteria.mileage - mileage_window, criteria.mileage + mileage_window),
            )
        if exclude_id is not None:
            q = q.where(HistoricalVehicle.id != exclude_id)
        candidates = list(db.scalars(q))
        if len(candidates) >= limit:
            break

    def distance(h: HistoricalVehicle) -> float:
        total = sum(((getattr(h, f) - getattr(criteria, f)) / scales[f]) ** 2 for f in DISTANCE_FIELDS)
        d = math.sqrt(total)
        d += CATEGORY_PENALTY * (h.fuel_type != criteria.fuel_type)
        d += CATEGORY_PENALTY * (h.transmission_type != criteria.transmission_type)
        return d

    scored = sorted(((distance(h), h.id, h) for h in candidates), key=lambda t: (t[0], t[1]))[:limit]
    return [
        SimilarVehicle(
            historical_id=h.id, vehicle_model=h.vehicle_model, mileage=h.mileage, vehicle_age=h.vehicle_age,
            reported_issues=h.reported_issues, accident_history=h.accident_history, engine_size=h.engine_size,
            fuel_type=h.fuel_type, transmission_type=h.transmission_type, last_price_sold=h.last_price_sold,
            turnaround_time=h.turnaround_time, distance=round(d, 4),
        )
        for d, _, h in scored
    ]


def get_prediction(db: Session, prediction_id: int) -> Prediction:
    p = db.get(Prediction, prediction_id)
    if p is None:
        raise NotFoundError(f"prediction {prediction_id} not found")
    return p


def compare(items: list[dict]) -> CompareResponse:
    """items: dicts with prediction_id, label, predicted_turnaround_days, vehicle.
    Sorted fastest first; ties keep the order they were given in."""
    ordered = sorted(enumerate(items), key=lambda t: (t[1]["predicted_turnaround_days"], t[0]))
    fastest_days = ordered[0][1]["predicted_turnaround_days"]
    result = [
        ComparedItem(
            rank=rank,
            prediction_id=it.get("prediction_id"),
            label=it.get("label") or (f"Prediction {it['prediction_id']}" if it.get("prediction_id") else f"Vehicle {i + 1}"),
            predicted_turnaround_days=it["predicted_turnaround_days"],
            days_slower_than_fastest=round(it["predicted_turnaround_days"] - fastest_days, 1),
            vehicle=it.get("vehicle"),
        )
        for rank, (i, it) in enumerate(ordered, start=1)
    ]
    return CompareResponse(
        ordered=result, fastest=result[0], slowest=result[-1],
        difference_days=round(result[-1].predicted_turnaround_days - result[0].predicted_turnaround_days, 1),
    )


def compare_by_ids(db: Session, ids: list[int]) -> CompareResponse:
    rows = [get_prediction(db, i) for i in ids]
    return compare([
        {"prediction_id": p.id, "label": f"Prediction {p.id} ({p.vehicle.get('vehicle_model')})",
         "predicted_turnaround_days": p.predicted_turnaround_days, "vehicle": p.vehicle}
        for p in rows
    ])
