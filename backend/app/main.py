"""
Car Sale Turn-Time Predictor API.

    uvicorn app.main:app --reload        (from the backend folder)
    docs: http://127.0.0.1:8000/docs
"""
from collections.abc import Iterator
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging

from fastapi import Depends, FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from . import config, services
from .db import Database, Explanation, Prediction
from .llm import Explainer, LLMRefusalError, LLMUnavailableError
from .model_service import TurnaroundModel
from .schemas import (CompareRequest, CompareResponse, ExplainRequest, ExplainResponse, HealthResponse,
                      Metrics, ModelInfoResponse, PredictResponse, SimilarRequest, SimilarResponse,
                      StoredPredictionResponse, VehicleInput)

log = logging.getLogger("turnaround_api")


class APIError(Exception):
    def __init__(self, status_code: int, error: str, message: str):
        self.status_code, self.error, self.message = status_code, error, message


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.startup_errors = []

    app.state.database = Database(config.DATABASE_URL)
    try:
        app.state.database.create_tables()
    except Exception as exc:
        app.state.startup_errors.append(f"database: {exc}")
        log.error("Database setup failed: %s", exc)

    app.state.model = None
    try:
        app.state.model = TurnaroundModel.load(config.MODEL_PATH, config.METADATA_PATH, config.MLFLOW_TRACKING_URI)
        log.info("Loaded %s %s (metrics from %s)", app.state.model.name, app.state.model.version,
                 app.state.model.metrics_source)
    except Exception as exc:
        app.state.startup_errors.append(f"model: {exc}")
        log.error("Model failed to load: %s", exc)

    if not hasattr(app.state, "explainer"):  # tests can inject a fake
        app.state.explainer = Explainer(config.LLM_MODEL, config.LLM_MAX_TOOL_ROUNDS)
    yield
    app.state.database.engine.dispose()


app = FastAPI(title="Car Sale Turn-Time Predictor API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])


# ---------- errors ----------
@app.exception_handler(RequestValidationError)
async def on_validation_error(request: Request, exc: RequestValidationError):
    details = []
    for err in exc.errors():
        field = ".".join(str(p) for p in err["loc"] if p != "body") or "body"
        msg = err["msg"].removeprefix("Value error, ")
        if err["type"] == "extra_forbidden":
            msg = "unknown field"
        elif err["type"] == "missing":
            msg = "required field is missing"
        details.append({"field": field, "message": msg})
    return JSONResponse({"error": "invalid_input", "details": details}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT)


@app.exception_handler(APIError)
async def on_api_error(request: Request, exc: APIError):
    return JSONResponse({"error": exc.error, "message": exc.message}, status_code=exc.status_code)


# ---------- dependencies ----------
def get_db(request: Request) -> Iterator[Session]:
    yield from request.app.state.database.session()


def get_model(request: Request) -> TurnaroundModel:
    model = request.app.state.model
    if model is None:
        raise APIError(503, "model_unavailable", "The prediction model isn't loaded. Check GET /health.")
    return model


def metrics_of(model: TurnaroundModel) -> Metrics:
    return Metrics(**model.metrics)


def as_utc(dt: datetime) -> datetime:
    """SQLite returns the stored UTC time without a timezone; PostgreSQL returns it in the server's timezone."""
    return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ---------- endpoints ----------
@app.get("/health", response_model=HealthResponse)
def health(request: Request):
    model = request.app.state.model
    db_ok = request.app.state.database.ping()
    ok = model is not None and db_ok
    return HealthResponse(status="ok" if ok else "degraded", model_loaded=model is not None, database_ok=db_ok,
                          model_version=model.version if model else None, detail=request.app.state.startup_errors)


@app.get("/model-info", response_model=ModelInfoResponse)
def model_info(model: TurnaroundModel = Depends(get_model)):
    return ModelInfoResponse(model=model.name, model_version=model.version, metrics=metrics_of(model),
                             baseline_metrics=model.metadata.get("baseline_metrics"),
                             training_ranges=model.training_ranges_by_field)


@app.post("/predict", response_model=PredictResponse, status_code=201)
def predict(vehicle: VehicleInput, db: Session = Depends(get_db), model: TurnaroundModel = Depends(get_model)):
    try:
        out = model.predict(vehicle)
    except Exception:
        log.exception("Prediction failed")
        raise APIError(500, "prediction_failed", "The model couldn't score this vehicle.")

    record = Prediction(
        vehicle=vehicle.model_dump(mode="json"), model_features=out.features,
        predicted_turnaround_days=out.days, model_name=model.name,
        model_version=model.version, mlflow_run_id=model.run_id,
    )
    try:
        db.add(record)
        db.commit()
    except Exception:
        db.rollback()
        log.exception("Saving prediction failed")
        raise APIError(503, "database_error", "The prediction was made but couldn't be saved. Try again.")

    return PredictResponse(
        prediction_id=record.id, predicted_turnaround_days=out.days, model=model.name,
        model_version=model.version, metrics=metrics_of(model), metrics_source=model.metrics_source,
        listing_month=out.listing_month, warnings=out.warnings, **model.range_for(out.days),
    )


@app.get("/predictions/{prediction_id}", response_model=StoredPredictionResponse)
def stored_prediction(prediction_id: int, db: Session = Depends(get_db), model: TurnaroundModel = Depends(get_model)):
    try:
        p = services.get_prediction(db, prediction_id)
    except services.NotFoundError as exc:
        raise APIError(404, "not_found", str(exc))

    warnings = model.out_of_range_warnings(p.model_features)  # not stored, so rebuilt
    if p.model_version == model.version:
        days_range = model.range_for(p.predicted_turnaround_days)
    else:  # another model's errors say nothing about this estimate
        days_range = {}
        warnings.append(f"this prediction was made with {p.model_version}; the metrics are for {model.version}")
    return StoredPredictionResponse(
        prediction_id=p.id, created_at=as_utc(p.created_at), vehicle=p.vehicle,
        predicted_turnaround_days=p.predicted_turnaround_days, model=p.model_name,
        model_version=p.model_version, metrics=metrics_of(model), warnings=warnings, **days_range,
    )


@app.post("/similar", response_model=SimilarResponse)
def similar(body: SimilarRequest, request: Request, db: Session = Depends(get_db)):
    model = request.app.state.model
    ranges = model.metadata.get("training_ranges") if model else None
    rows = services.find_similar(db, body.vehicle, body.limit, body.exclude_historical_id, ranges)
    return SimilarResponse(count=len(rows), similarity_rule=services.SIMILARITY_RULE, results=rows)


@app.post("/compare", response_model=CompareResponse)
def compare(body: CompareRequest, db: Session = Depends(get_db)):
    if body.prediction_ids is not None:
        try:
            return services.compare_by_ids(db, body.prediction_ids)
        except services.NotFoundError as exc:
            raise APIError(404, "not_found", str(exc))
    return services.compare([p.model_dump() for p in body.predictions])


@app.post("/explain", response_model=ExplainResponse)
def explain(body: ExplainRequest, request: Request, db: Session = Depends(get_db),
            model: TurnaroundModel = Depends(get_model)):
    try:
        prediction = services.get_prediction(db, body.prediction_id)
        for pid in body.compare_with_prediction_ids or []:
            services.get_prediction(db, pid)
    except services.NotFoundError as exc:
        raise APIError(404, "not_found", str(exc))

    explainer: Explainer = request.app.state.explainer
    compare_ids = body.compare_with_prediction_ids

    possible_matches = (
        db.query(Explanation)
        .filter(
            Explanation.prediction_id == prediction.id,
            Explanation.prompt_version == config.PROMPT_VERSION,
            Explanation.question == body.question,
        )
        .order_by(Explanation.id.desc())
        .all()
    )
    saved = next(
        (
            item for item in possible_matches
            if item.compare_with_prediction_ids == compare_ids
        ),
        None,
    )

    if saved:
        return ExplainResponse(
            prediction_id=prediction.id,
            explanation_id=saved.id,
            cached=True,
            predicted_turnaround_days=prediction.predicted_turnaround_days,
            explanation=saved.explanation,
            tool_calls=saved.tool_calls,
            llm_model=saved.llm_model,
            prompt_version=saved.prompt_version,
        )

    try:
        text, tool_calls = explainer.explain(
            db, prediction, model.metrics, compare_ids, body.question,
            model.metadata.get("training_ranges"),
            # another model's test errors say nothing about this estimate
            model.range_for(prediction.predicted_turnaround_days)
            if prediction.model_version == model.version else None,
        )
    except LLMRefusalError as exc:
        raise APIError(422, "llm_refused", str(exc))
    except LLMUnavailableError as exc:
        raise APIError(503, "llm_unavailable", str(exc))

    saved = Explanation(
        prediction_id=prediction.id,
        prompt_version=config.PROMPT_VERSION,
        llm_model=explainer.model,
        question=body.question,
        compare_with_prediction_ids=compare_ids,
        explanation=text,
        tool_calls=[call.model_dump(mode="json") for call in tool_calls],
    )
    try:
        db.add(saved)
        db.commit()
        db.refresh(saved)
    except Exception:
        db.rollback()
        log.exception("Saving explanation failed")
        raise APIError(
            503, "database_error", "The explanation was generated but couldn't be saved."
        )

    return ExplainResponse(
        prediction_id=prediction.id,
        explanation_id=saved.id,
        cached=False,
        predicted_turnaround_days=prediction.predicted_turnaround_days,
        explanation=text,
        tool_calls=tool_calls,
        llm_model=explainer.model,
        prompt_version=config.PROMPT_VERSION,
    )