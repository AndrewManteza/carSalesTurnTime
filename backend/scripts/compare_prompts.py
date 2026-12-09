"""Compare v1, v2, and v3 prompts on five different vehicles."""

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app import config, llm  # noqa: E402
from app.llm import check_explanation  # noqa: E402
from app.main import app  # noqa: E402


VEHICLES = [
    {
        "vehicle_model": "Car",
        "mileage": 36000,
        "vehicle_age": 2,
        "reported_issues": 0,
        "accident_history": 0,
        "maintenance_history": "Good",
        "service_history": 8,
        "from_last_service": 60,
        "need_maintenance": 0,
        "fuel_type": "Petrol",
        "transmission_type": "Automatic",
        "engine_size": 1600,
        "fuel_efficiency": 15.2,
        "tire_condition": "New",
        "owner_type": "First",
        "average_market_price": 18500,
        "asking_price": 18000,
        "listing_date": "2026-03-15",
    },
    {
        "vehicle_model": "Car",
        "mileage": 45000,
        "vehicle_age": 4,
        "reported_issues": 1,
        "accident_history": 0,
        "maintenance_history": "Good",
        "service_history": 7,
        "from_last_service": 100,
        "need_maintenance": 0,
        "fuel_type": "Petrol",
        "transmission_type": "Automatic",
        "engine_size": 1600,
        "fuel_efficiency": 15.2,
        "tire_condition": "Good",
        "owner_type": "First",
        "average_market_price": 18500,
        "asking_price": 19000,
        "listing_date": "2026-03-15",
    },
    {
        "vehicle_model": "Car",
        "mileage": 54000,
        "vehicle_age": 5,
        "reported_issues": 2,
        "accident_history": 1,
        "maintenance_history": "Good",
        "service_history": 6,
        "from_last_service": 120,
        "need_maintenance": 0,
        "fuel_type": "Petrol",
        "transmission_type": "Automatic",
        "engine_size": 1600,
        "fuel_efficiency": 15.2,
        "tire_condition": "Good",
        "owner_type": "First",
        "average_market_price": 18500,
        "asking_price": 18900,
        "listing_date": "2026-03-15",
    },
    {
        "vehicle_model": "Car",
        "mileage": 68000,
        "vehicle_age": 7,
        "reported_issues": 3,
        "accident_history": 1,
        "maintenance_history": "Average",
        "service_history": 4,
        "from_last_service": 250,
        "need_maintenance": 1,
        "fuel_type": "Diesel",
        "transmission_type": "Manual",
        "engine_size": 1800,
        "fuel_efficiency": 15.2,
        "tire_condition": "Good",
        "owner_type": "Second",
        "average_market_price": 18500,
        "asking_price": 20000,
        "listing_date": "2026-03-15",
    },
    {
        "vehicle_model": "Car",
        "mileage": 78000,
        "vehicle_age": 9,
        "reported_issues": 4,
        "accident_history": 2,
        "maintenance_history": "Poor",
        "service_history": 3,
        "from_last_service": 300,
        "need_maintenance": 1,
        "fuel_type": "Diesel",
        "transmission_type": "Manual",
        "engine_size": 2000,
        "fuel_efficiency": 15.2,
        "tire_condition": "Worn Out",
        "owner_type": "Third",
        "average_market_price": 18500,
        "asking_price": 17500,
        "listing_date": "2026-03-15",
    },
]


def main():
    original_version = config.PROMPT_VERSION
    original_prompt = llm.SYSTEM_PROMPT
    results = []

    try:
        with TestClient(app) as client:
            predictions = []

            for vehicle in VEHICLES:
                response = client.post("/predict", json=vehicle)
                if response.status_code != 201:
                    raise RuntimeError(
                        f"/predict failed ({response.status_code}): {response.text}"
                    )
                predictions.append(response.json())

            for version in ("v1", "v2", "v3"):
                prompt_path = BACKEND_DIR / "prompts" / f"{version}.md"
                if not prompt_path.is_file():
                    raise RuntimeError(f"Prompt file is missing: {prompt_path}")

                config.PROMPT_VERSION = version
                llm.SYSTEM_PROMPT = prompt_path.read_text(encoding="utf-8").strip()

                for index, prediction in enumerate(predictions):
                    response = client.post(
                        "/explain",
                        json={"prediction_id": prediction["prediction_id"]},
                    )
                    item = {
                        "vehicle_number": index + 1,
                        "prediction_id": prediction["prediction_id"],
                        "prompt_version": version,
                        "status_code": response.status_code,
                    }

                    if response.status_code == 200:
                        body = response.json()
                        item["explanation"] = body["explanation"]
                        item["check_problems"] = check_explanation(
                            body["explanation"],
                            body["predicted_turnaround_days"],
                        )
                    else:
                        item["error"] = response.text

                    results.append(item)
    finally:
        config.PROMPT_VERSION = original_version
        llm.SYSTEM_PROMPT = original_prompt

    output_path = BACKEND_DIR / "prompt_comparison.json"
    output_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Saved prompt comparison to {output_path}")


if __name__ == "__main__":
    main()