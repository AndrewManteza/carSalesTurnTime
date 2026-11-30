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


class FakeMessages:
    """Returns scripted responses in order and records each request."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        return self.script.pop(0)


def text_response(text):
    return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=text)])


def tool_response(*calls):
    blocks = [SimpleNamespace(type="tool_use", id=f"toolu_{i}", name=name, input=args)
              for i, (name, args) in enumerate(calls)]
    return SimpleNamespace(stop_reason="tool_use", content=blocks)


def fake_explainer(*script):
    messages = FakeMessages(script)
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return Explainer("fake-model", max_rounds=3, client=client), messages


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
