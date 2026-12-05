"""Test setup: a temporary SQLite database with part of the historical data,
the real Lasso pipeline, and a scripted fake LLM client (no network calls)."""
from pathlib import Path
from types import SimpleNamespace
import sys

import pandas as pd
import pytest
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from app import config  # noqa: E402
from app.db import Database  # noqa: E402
from app.llm import Explainer  # noqa: E402
from scripts.load_historical import load  # noqa: E402

VALID_VEHICLE = {
    "vehicle_model": "Car", "mileage": 54000, "vehicle_age": 5, "reported_issues": 2,
    "accident_history": 1, "maintenance_history": "Good", "service_history": 6,
    "from_last_service": 120, "need_maintenance": 0, "fuel_type": "Petrol",
    "transmission_type": "Automatic", "engine_size": 1600, "fuel_efficiency": 15.2,
    "tire_condition": "Good", "owner_type": "First", "average_market_price": 18500,
    "asking_price": 18900, "listing_date": "2026-03-15",
}


class FakeModels:
    """Returns scripted Gemini responses and records each request."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append({**kwargs, "contents": list(kwargs["contents"])})
        return self.script.pop(0)


def text_response(text):
    from google.genai import types

    content = types.Content(role="model", parts=[types.Part.from_text(text=text)])
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=content)]
    )


def tool_response(*calls):
    from google.genai import types

    parts = [
        types.Part(function_call=types.FunctionCall(name=name, args=args))
        for name, args in calls
    ]
    content = types.Content(role="model", parts=parts)
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=content)]
    )


def fake_explainer(*script):
    models = FakeModels(script)
    client = SimpleNamespace(models=models)
    return Explainer("fake-model", max_rounds=3, client=client), models


@pytest.fixture(scope="session")
def test_db_url(tmp_path_factory):
    path = tmp_path_factory.mktemp("db") / "test.db"
    url = f"sqlite:///{path.as_posix()}"
    csv = tmp_path_factory.mktemp("csv") / "sample.csv"
    pd.read_csv(BACKEND / "data" / "Full_synthetic.csv", nrows=3000).to_csv(csv, index=False)
    load(Database(url), csv)
    return url


@pytest.fixture()
def client(test_db_url, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", test_db_url)
    from app.main import app
    if hasattr(app.state, "explainer"):
        del app.state.explainer
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def make_prediction(client):
    def _make(**overrides):
        r = client.post("/predict", json={**VALID_VEHICLE, **overrides})
        assert r.status_code == 201, r.text
        return r.json()
    return _make
