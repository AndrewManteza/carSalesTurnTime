from datetime import datetime
import json

import pandas as pd
import pytest
from sqlalchemy import select

from app import config
from app.db import Database, Prediction
from app.features import CATEGORIES, FEATURES, ORDINALS, add_derived_features, listing_month
from app.model_service import ModelNotLoadedError, TurnaroundModel
from app.schemas import VehicleInput
from tests.conftest import BACKEND, VALID_VEHICLE, fake_explainer, text_response, tool_response


def fields(resp):
    return {d["field"] for d in resp.json()["details"]}


# ---------- model loading ----------
def test_model_loads_with_training_features():
    m = TurnaroundModel.load(config.MODEL_PATH, config.METADATA_PATH)
    assert m.metadata["features"] == FEATURES
    assert set(m.metrics) == {"mae", "rmse", "r2"}


def test_missing_model_file_raises(tmp_path):
    with pytest.raises(ModelNotLoadedError):
        TurnaroundModel.load(tmp_path / "x.joblib", tmp_path / "x.json")


def test_api_features_match_training_rule():
    """The row the API builds must equal the row training builds from the same raw data."""
    m = TurnaroundModel.load(config.MODEL_PATH, config.METADATA_PATH)
    raw = pd.read_csv(BACKEND / "data" / "Full_synthetic.csv", nrows=1)
    trained_row = add_derived_features(raw)[FEATURES].iloc[0].to_dict()
    r = raw.iloc[0]
    v = VehicleInput(
        vehicle_model=r.Vehicle_Model, mileage=int(r.Mileage), vehicle_age=int(r.Vehicle_Age),
        reported_issues=int(r.Reported_Issues), accident_history=int(r.Accident_History),
        maintenance_history=r.Maintenance_History, service_history=int(r.Service_History),
        from_last_service=int(r["From last service"]), need_maintenance=int(r.Need_Maintenance),
        fuel_type=r.Fuel_Type, transmission_type=r.Transmission_Type, engine_size=int(r.Engine_Size),
        fuel_efficiency=float(r.Fuel_Efficiency), tire_condition=r.Tire_Condition, owner_type=r.Owner_Type,
        average_market_price=float(r.Average_Price_Sold), asking_price=float(r.Last_Price_Sold),
        listing_date=pd.Timestamp(r.Date_Added).date())
    api_row, _ = m.build_features(v)
    assert api_row == pytest.approx(trained_row)


def test_listing_month_rule():
    assert listing_month("2025-02-28") == 2


# ---------- /health ----------
def test_health_ok(client):
    body = client.get("/health").json()
    assert body == {**body, "status": "ok", "model_loaded": True, "database_ok": True}


# ---------- CORS ----------
@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://127.0.0.1:5173", "http://127.0.0.1:3000"])
def test_cors_allows_local_frontend(client, origin):
    r = client.get("/health", headers={"Origin": origin})
    assert r.headers["access-control-allow-origin"] == origin


def test_cors_ignores_other_origins(client):
    r = client.get("/health", headers={"Origin": "http://example.com"})
    assert "access-control-allow-origin" not in r.headers


# ---------- /model-info ----------
def test_model_info(client):
    r = client.get("/model-info")
    assert r.status_code == 200
    body = r.json()
    meta = json.loads(config.METADATA_PATH.read_text())
    assert body["model"] == "LassoCV" and body["model_version"] == meta["model_version"]
    assert body["metrics"] == pytest.approx(meta["metrics"])
    assert body["baseline_metrics"] == meta["baseline_metrics"]
    assert body["metrics"]["mae"] < body["baseline_metrics"]["mae"]
    assert "synthetic" in body["metrics_note"]
    assert body["units"]["engine_size"] == "cc" and body["units"]["mileage"] == "km"


def test_model_info_allowed_values(client):
    allowed = client.get("/model-info").json()["allowed_values"]
    assert set(allowed["vehicle_model"]) == {"Bus", "Car", "Motorcycle", "SUV", "Truck", "Van"}
    assert "Hybrid" not in allowed["fuel_type"]
    assert allowed["need_maintenance"] == [0, 1]
    # same values the model was trained on
    for column, values in {**CATEGORIES, **ORDINALS}.items():
        assert allowed[column.lower()] == values


def test_model_info_ranges_use_api_field_names(client):
    ranges = client.get("/model-info").json()["training_ranges"]
    meta = json.loads(config.METADATA_PATH.read_text())["training_ranges"]
    assert set(ranges) <= set(VehicleInput.model_fields)
    assert ranges["asking_price"] == meta["Last_Price_Sold"]
    assert ranges["average_market_price"] == meta["Average_Price_Sold"]
    assert ranges["from_last_service"] == meta["From last service"]


def test_model_info_503_when_model_missing(client, monkeypatch):
    from app.main import app
    monkeypatch.setattr(app.state, "model", None)
    r = client.get("/model-info")
    assert r.status_code == 503 and r.json()["error"] == "model_unavailable"


# ---------- /predict ----------
def test_predict_returns_prediction_and_saves_it(client, test_db_url):
    r = client.post("/predict", json=VALID_VEHICLE)
    assert r.status_code == 201
    body = r.json()
    meta = json.loads(config.METADATA_PATH.read_text())
    assert body["model"] == "LassoCV" and body["model_version"] == meta["model_version"]
    assert body["predicted_turnaround_days"] > 0
    assert body["listing_month"] == 3
    assert body["metrics"] == pytest.approx(meta["metrics"], abs=1e-3)

    with Database(test_db_url).SessionLocal() as s:
        saved = s.scalar(select(Prediction).where(Prediction.id == body["prediction_id"]))
    assert saved.predicted_turnaround_days == body["predicted_turnaround_days"]
    assert saved.vehicle["vehicle_model"] == "Car"


def test_more_issues_means_longer_turnaround(make_prediction):
    low = make_prediction(reported_issues=0)["predicted_turnaround_days"]
    high = make_prediction(reported_issues=5)["predicted_turnaround_days"]
    assert high > low


def test_out_of_range_input_gets_warning(make_prediction):
    body = make_prediction(mileage=250_000)
    assert any("Mileage" in w for w in body["warnings"])


@pytest.mark.parametrize("overrides", [
    {},
    {"asking_price": 5000},  # far below market: the estimate is raised to 1 day
])
def test_predict_returns_range(make_prediction, overrides):
    body = make_prediction(**overrides)
    assert 1 <= body["range_low_days"] <= body["predicted_turnaround_days"] <= body["range_high_days"]
    assert "synthetic" in body["range_note"]


def test_range_uses_offsets_from_training(make_prediction):
    body = make_prediction()
    interval = json.loads(config.METADATA_PATH.read_text())["prediction_interval"]
    days = body["predicted_turnaround_days"]
    assert body["range_low_days"] == pytest.approx(days + interval["low_offset"], abs=0.051)
    assert body["range_high_days"] == pytest.approx(days + interval["high_offset"], abs=0.051)


def test_predict_works_without_interval(make_prediction, monkeypatch):
    from app.main import app
    old = {k: v for k, v in app.state.model.metadata.items() if k != "prediction_interval"}
    monkeypatch.setattr(app.state.model, "metadata", old)
    body = make_prediction()
    assert body["predicted_turnaround_days"] > 0
    assert body["range_low_days"] is None and body["range_high_days"] is None


@pytest.mark.parametrize("overrides, field", [
    ({"mileage": -10}, "mileage"),
    ({"vehicle_age": -1}, "vehicle_age"),
    ({"vehicle_model": "Spaceship"}, "vehicle_model"),
    ({"fuel_type": "Hydrogen"}, "fuel_type"),
    ({"need_maintenance": 2}, "need_maintenance"),
    ({"asking_price": 0}, "asking_price"),
    ({"listing_date": "2030-01-01"}, "listing_date"),
    ({"colour": "red"}, "colour"),
])
def test_predict_rejects_invalid_values(client, overrides, field):
    r = client.post("/predict", json={**VALID_VEHICLE, **overrides})
    assert r.status_code == 422
    assert r.json()["error"] == "invalid_input"
    assert field in fields(r)


def test_predict_rejects_missing_field(client):
    body = {k: v for k, v in VALID_VEHICLE.items() if k != "mileage"}
    r = client.post("/predict", json=body)
    assert r.status_code == 422
    assert {"field": "mileage", "message": "required field is missing"} in r.json()["details"]


def test_predict_503_when_model_missing(client):
    from app.main import app
    saved, app.state.model = app.state.model, None
    try:
        r = client.post("/predict", json=VALID_VEHICLE)
        assert r.status_code == 503 and r.json()["error"] == "model_unavailable"
    finally:
        app.state.model = saved


# ---------- /predictions/{id} ----------
def test_stored_prediction_matches_predict(client, make_prediction):
    made = make_prediction(mileage=250_000)
    r = client.get(f"/predictions/{made['prediction_id']}")
    assert r.status_code == 200
    body = r.json()
    assert body["vehicle"] == {**VALID_VEHICLE, "mileage": 250_000}
    assert datetime.fromisoformat(body["created_at"]).tzinfo is not None
    for key in ("prediction_id", "predicted_turnaround_days", "model", "model_version", "metrics", "warnings",
                "range_low_days", "range_high_days", "range_note"):
        assert body[key] == made[key]
    assert any("Mileage" in w for w in body["warnings"])


def test_stored_prediction_from_older_model_says_so(client, make_prediction, test_db_url):
    pid = make_prediction()["prediction_id"]
    with Database(test_db_url).SessionLocal() as s:
        s.get(Prediction, pid).model_version = "baseline-v1"
        s.commit()
    body = client.get(f"/predictions/{pid}").json()
    assert body["model_version"] == "baseline-v1"
    assert any("baseline-v1" in w for w in body["warnings"])
    assert body["range_low_days"] is None


@pytest.mark.parametrize("stored", ["2026-12-08T15:00:00", "2026-12-08T10:00:00-05:00"])
def test_created_at_is_always_utc(stored):
    from app.main import as_utc
    assert as_utc(datetime.fromisoformat(stored)).isoformat() == "2026-12-08T15:00:00+00:00"


def test_stored_prediction_unknown_id_404(client):
    r = client.get("/predictions/999999")
    assert r.status_code == 404 and r.json()["error"] == "not_found"


# ---------- /similar ----------
def test_similar_returns_closest_same_model(client):
    r = client.post("/similar", json={"vehicle": VALID_VEHICLE, "limit": 5})
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 5
    assert all(v["vehicle_model"] == "Car" for v in body["results"])
    dists = [v["distance"] for v in body["results"]]
    assert dists == sorted(dists)
    assert all("turnaround_time" in v for v in body["results"])


def test_similar_excludes_the_vehicle_itself(client):
    first = client.post("/similar", json={"vehicle": VALID_VEHICLE, "limit": 1}).json()["results"][0]
    r = client.post("/similar", json={"vehicle": first, "limit": 3,
                                      "exclude_historical_id": first["historical_id"]})
    assert first["historical_id"] not in [v["historical_id"] for v in r.json()["results"]]


def test_similar_validates_limit(client):
    r = client.post("/similar", json={"vehicle": VALID_VEHICLE, "limit": 0})
    assert r.status_code == 422 and "limit" in fields(r)


# ---------- /compare ----------
def test_compare_by_ids_orders_fastest_first(client, make_prediction):
    slow = make_prediction(reported_issues=5, accident_history=3)
    fast = make_prediction(reported_issues=0, accident_history=0)
    r = client.post("/compare", json={"prediction_ids": [slow["prediction_id"], fast["prediction_id"]]})
    assert r.status_code == 200
    body = r.json()
    assert body["fastest"]["prediction_id"] == fast["prediction_id"]
    assert body["slowest"]["prediction_id"] == slow["prediction_id"]
    assert body["difference_days"] == pytest.approx(
        slow["predicted_turnaround_days"] - fast["predicted_turnaround_days"], abs=0.05)


def test_compare_with_results(client):
    r = client.post("/compare", json={"predictions": [
        {"label": "A", "predicted_turnaround_days": 40.0},
        {"label": "B", "predicted_turnaround_days": 31.5},
        {"label": "C", "predicted_turnaround_days": 52.0}]})
    body = r.json()
    assert [i["label"] for i in body["ordered"]] == ["B", "A", "C"]
    assert body["difference_days"] == 20.5


@pytest.mark.parametrize("payload", [
    {"prediction_ids": [1]},
    {"prediction_ids": [1, 1]},
    {},
    {"prediction_ids": [1, 2], "predictions": [{"predicted_turnaround_days": 3}, {"predicted_turnaround_days": 4}]},
])
def test_compare_rejects_bad_input(client, payload):
    assert client.post("/compare", json=payload).status_code == 422


def test_compare_unknown_id_404(client, make_prediction):
    p = make_prediction()
    r = client.post("/compare", json={"prediction_ids": [p["prediction_id"], 999999]})
    assert r.status_code == 404


# ---------- /explain ----------
def test_explain_runs_tool_and_returns_text(client, make_prediction):
    from app.main import app
    p = make_prediction()
    app.state.explainer, calls = fake_explainer(
        tool_response(("get_similar_vehicles", {"limit": 3})),
                text_response(
            f"This car is predicted to take {p['predicted_turnaround_days']} days to sell."
        ),
    )
    r = client.post("/explain", json={"prediction_id": p["prediction_id"]})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["explanation"].startswith("This car")
    assert body["predicted_turnaround_days"] == p["predicted_turnaround_days"]
    assert body["tool_calls"][0]["tool"] == "get_similar_vehicles"
    assert len(body["tool_calls"][0]["output"]["results"]) == 3
    # the prediction the LLM saw is the stored one
    prompt = calls.calls[0]["contents"][0].parts[0].text
    assert str(p["predicted_turnaround_days"]) in prompt
    # the model is told the data's units (mileage is km, not miles)
    system = calls.calls[0]["config"].system_instruction
    assert "kilometres" in system and "never \"miles\"" in system
    # second request carries the tool result back
    tool_reply = calls.calls[1]["contents"][-1]
    assert tool_reply.role == "user"
    assert tool_reply.parts[0].function_response.name == "get_similar_vehicles"


def test_explain_compare_tool_only_allows_requested_ids(client, make_prediction):
    from app.main import app
    a, b, other = make_prediction(), make_prediction(vehicle_age=9), make_prediction(mileage=70000)
    app.state.explainer, calls = fake_explainer(
        tool_response(("compare_vehicle_predictions", {"prediction_ids": [a["prediction_id"], other["prediction_id"]]})),
        tool_response(("compare_vehicle_predictions", {"prediction_ids": [a["prediction_id"], b["prediction_id"]]})),
        text_response(f"Car A is quicker, with a stored estimate of {a['predicted_turnaround_days']} days."
        ),
    )
    r = client.post("/explain", json={"prediction_id": a["prediction_id"],
                                      "compare_with_prediction_ids": [b["prediction_id"]]})
    assert r.status_code == 200
    first_result = calls.calls[1]["contents"][-1]
    assert first_result.role == "user"
    assert first_result.parts[0].function_response.name == "compare_vehicle_predictions"
    tool_calls = r.json()["tool_calls"]
    assert len(tool_calls) == 2
    assert tool_calls[0]["output"] == {}
    assert str(other["prediction_id"]) in tool_calls[0]["error"]
    assert tool_calls[1]["error"] is None


def test_explain_unknown_prediction_404(client):
    assert client.post("/explain", json={"prediction_id": 999999}).status_code == 404


def test_explain_reports_llm_unavailable(client, make_prediction):
    from types import SimpleNamespace
    from app.llm import Explainer, LLMUnavailableError
    from app.main import app

    class Broken:
        def generate_content(self, **kwargs):
            raise LLMUnavailableError("LLM API key is missing or invalid")

    app.state.explainer = Explainer("x", client=SimpleNamespace(models=Broken()))
    r = client.post("/explain", json={"prediction_id": make_prediction()["prediction_id"]})
    assert r.status_code == 503 and r.json()["error"] == "llm_unavailable"

def test_explain_retries_gemini_503(client, make_prediction, monkeypatch):
    from types import SimpleNamespace
    from google.genai import errors
    from app.llm import Explainer
    from app.main import app

    class FailsOnce:
        def __init__(self):
            self.calls = 0

        def generate_content(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                raise errors.ServerError(
                    503,
                    {"error": {"message": "temporary outage"}},
                    None,
                )
            return text_response(
    f"This estimate is {prediction['predicted_turnaround_days']} days and is a guide."
)

    fake = FailsOnce()
    monkeypatch.setattr("app.llm.time.sleep", lambda seconds: None)
    app.state.explainer = Explainer(
        "fake-model",
        client=SimpleNamespace(models=fake),
    )

    prediction = make_prediction()
    response = client.post(
        "/explain",
        json={"prediction_id": prediction["prediction_id"]},
    )

    assert response.status_code == 200, response.text
    assert fake.calls == 2

def test_explain_retries_answer_that_says_miles(client, make_prediction):
    from app.main import app

    p = make_prediction()
    app.state.explainer, calls = fake_explainer(
        text_response("This car may take 40 miles to sell."),
        text_response(
            f"This car is predicted to take {p['predicted_turnaround_days']} days to sell."
        ),
    )

    r = client.post("/explain", json={"prediction_id": p["prediction_id"]})

    assert r.status_code == 200, r.text
    assert "miles" not in r.json()["explanation"].lower()
    assert len(calls.calls) == 2

def test_explain_returns_503_when_both_answers_fail_checks(client, make_prediction):
    from app.main import app

    p = make_prediction()
    app.state.explainer, calls = fake_explainer(
        text_response("This car may take 40 miles to sell."),
        text_response("This car may take 50 miles to sell."),
    )

    r = client.post("/explain", json={"prediction_id": p["prediction_id"]})

    assert r.status_code == 503, r.text
    assert r.json()["error"] == "llm_unavailable"
    assert len(calls.calls) == 2

def test_explain_retries_answer_with_wrong_prediction_number(client, make_prediction):
    from app.main import app

    p = make_prediction()
    wrong_days = p["predicted_turnaround_days"] + 1
    app.state.explainer, calls = fake_explainer(
        text_response(f"This car is predicted to take {wrong_days} days to sell."),
        text_response(
            f"This car is predicted to take {p['predicted_turnaround_days']} days to sell."
        ),
    )

    r = client.post("/explain", json={"prediction_id": p["prediction_id"]})

    assert r.status_code == 200, r.text
    assert str(p["predicted_turnaround_days"]) in r.json()["explanation"]
    assert len(calls.calls) == 2

def test_prompt_v1_is_sent_to_gemini(client, make_prediction, monkeypatch, request):
    import importlib
    from types import SimpleNamespace

    from app import config, llm
    from app.main import app
    from tests.conftest import FakeModels

    original_version = config.PROMPT_VERSION
    monkeypatch.setattr(config, "PROMPT_VERSION", "v1")
    llm = importlib.reload(llm)

    def restore_prompt():
        config.PROMPT_VERSION = original_version
        importlib.reload(llm)

    request.addfinalizer(restore_prompt)

    p = make_prediction()
    models = FakeModels([
        text_response(
            f"This car is predicted to take {p['predicted_turnaround_days']} days to sell."
        )
    ])
    app.state.explainer = llm.Explainer(
        "fake-model",
        max_rounds=3,
        client=SimpleNamespace(models=models),
    )

    r = client.post("/explain", json={"prediction_id": p["prediction_id"]})

    assert r.status_code == 200, r.text
    assert r.json()["prompt_version"] == "v1"
    sent = models.calls[0]["config"].system_instruction
    assert sent.startswith("Explain this vehicle turnaround prediction in simple English.")
    assert "Format: plain text only" in sent


@pytest.mark.parametrize("version", ["v1", "v2", "v3"])
def test_every_prompt_asks_for_plain_text(version):
    text = (BACKEND / "prompts" / f"{version}.md").read_text(encoding="utf-8")
    assert "Format: plain text only" in text


@pytest.mark.parametrize(("text", "expected"), [
    ("It should take about 22.2 days.", []),
    ("It should take about 22 days to sell.", []),
    ("22.2 days. These are synthetic examples, not verified real sales.", []),
    ("Expect 22.2 days, based on real sales.", ["the answer calls the records real sales"]),
    ("Expect 22.2 days.\n\n### Details\n**Car**", ["the answer uses Markdown; write plain text"]),
    ("Expect 22.25 days and 50,000 miles.", ["the stored prediction number is missing", "the answer uses miles"]),
])
def test_check_explanation(text, expected):
    from app.llm import check_explanation
    assert check_explanation(text, 22.2) == expected


def test_rewrite_request_includes_the_rejected_answer(client, make_prediction):
    from types import SimpleNamespace

    from app.llm import Explainer
    from app.main import app
    from tests.conftest import FakeModels

    p = make_prediction()
    days = p["predicted_turnaround_days"]
    models = FakeModels([text_response(f"About {days} days, from real sales."),
                         text_response(f"About {days} days. These are synthetic examples.")])
    app.state.explainer = Explainer("fake-model", client=SimpleNamespace(models=models))

    r = client.post("/explain", json={"prediction_id": p["prediction_id"]})

    assert r.status_code == 200, r.text
    retry_contents = models.calls[1]["contents"]
    assert [c.role for c in retry_contents] == ["user", "model", "user"]
    assert "real sales" in retry_contents[1].parts[0].text


def test_explain_sends_the_range_to_gemini(client, make_prediction):
    from types import SimpleNamespace

    from app.llm import Explainer
    from app.main import app
    from tests.conftest import FakeModels

    p = make_prediction()
    models = FakeModels([text_response(f"About {p['predicted_turnaround_days']} days.")])
    app.state.explainer = Explainer("fake-model", client=SimpleNamespace(models=models))

    r = client.post("/explain", json={"prediction_id": p["prediction_id"]})

    assert r.status_code == 200, r.text
    sent = models.calls[0]["contents"][0].parts[0].text
    assert '"likely_range_days"' in sent
    assert f'"range_low_days": {p["range_low_days"]}' in sent

def test_explain_saves_and_reuses_cached_answer(client, make_prediction):
    from app.main import app

    p = make_prediction()
    days = p["predicted_turnaround_days"]
    app.state.explainer, calls = fake_explainer(
        text_response(f"The stored prediction is {days} days. This is a guide."),
        text_response(f"The stored prediction is {days} days. This is a guide."),
    )

    request_body = {
        "prediction_id": p["prediction_id"],
        "question": "What does this estimate mean?",
    }

    first = client.post("/explain", json=request_body)
    assert first.status_code == 200, first.text
    assert first.json()["cached"] is False
    assert first.json()["explanation_id"] is not None
    assert len(calls.calls) == 1

    second = client.post("/explain", json=request_body)
    assert second.status_code == 200, second.text
    assert second.json()["cached"] is True
    assert second.json()["explanation_id"] == first.json()["explanation_id"]
    assert len(calls.calls) == 1

    different_question = {
        **request_body,
        "question": "Why did the model predict this number?",
    }
    third = client.post("/explain", json=different_question)
    assert third.status_code == 200, third.text
    assert third.json()["cached"] is False
    assert len(calls.calls) == 2