"""
/explain: Claude explains a stored Lasso prediction. It can call two tools,
both backed by the deterministic code in services.py:

  find_similar_vehicles  - comparable historical_vehicles rows for this prediction's vehicle
  compare_predictions    - rank predictions the user asked to compare

The model only reads numbers from the prediction and tool results; it can't
produce or change a prediction.
"""
import json
import logging

import anthropic
from sqlalchemy.orm import Session

from . import services
from .db import Prediction
from .schemas import SimilarCriteria, ToolCallRecord

log = logging.getLogger(__name__)

SYSTEM_PROMPT = """You explain used-car turnaround predictions to sellers and buyers.

The predicted number of days comes from a Lasso regression model. Treat it as fixed:
never recalculate it, round it differently, or suggest a different number. Only quote
numbers that appear in the prediction details or in tool results.

You have two tools. Call find_similar_vehicles when sold comparable cars would help the
explanation. Call compare_predictions only when the user gave other prediction IDs to
compare with. Don't call a tool you don't need.

Write 120 to 200 words of plain English for a non-technical reader. Say which vehicle
details most likely push the estimate up or down (more reported issues, accidents, age,
mileage, pending maintenance and an asking price above the market average all lengthen
the time to sell in this model). Say the estimate is typically off by about the MAE
given. Don't give financial advice or promise a sale date."""

TOOLS = [
    {
        "name": "find_similar_vehicles",
        "description": (
            "Returns sold vehicles from the historical table that are closest to the vehicle in "
            "this prediction (same model type, similar age, mileage, issues, accidents and engine "
            "size), with how many days each took to sell."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "How many vehicles to return, 1-10."},
            },
            "required": ["limit"],
            "additionalProperties": False,
        },
    },
    {
        "name": "compare_predictions",
        "description": (
            "Ranks stored predictions from shortest to longest predicted turnaround and gives "
            "the gap in days. Only the prediction IDs listed in the request may be used."
        ),
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "prediction_ids": {
                    "type": "array", "items": {"type": "integer"},
                    "description": "Two or more prediction IDs from the allowed list.",
                },
            },
            "required": ["prediction_ids"],
            "additionalProperties": False,
        },
    },
]


class LLMUnavailableError(RuntimeError):
    pass


class LLMRefusalError(RuntimeError):
    pass


class Explainer:
    def __init__(self, model: str, max_rounds: int = 4, client=None):
        self.model = model
        self.max_rounds = max_rounds
        self._client = client

    @property
    def client(self):
        if self._client is None:
            try:
                self._client = anthropic.Anthropic()
            except Exception as exc:
                raise LLMUnavailableError(f"LLM client couldn't start: {exc}") from exc
        return self._client

    # ----- tools -----
    def _run_tool(self, name: str, args: dict, db: Session, prediction: Prediction,
                  allowed_ids: set[int], training_ranges: dict | None) -> dict:
        if name == "find_similar_vehicles":
            limit = args.get("limit", 5)
            if not isinstance(limit, int) or not 1 <= limit <= 10:
                raise ValueError("limit must be an integer from 1 to 10")
            criteria = SimilarCriteria.model_validate(prediction.vehicle)
            rows = services.find_similar(db, criteria, limit, training_ranges=training_ranges)
            return {"similarity_rule": services.SIMILARITY_RULE,
                    "results": [r.model_dump() for r in rows]}
        if name == "compare_predictions":
            ids = args.get("prediction_ids") or []
            if len(ids) < 2 or len(set(ids)) != len(ids):
                raise ValueError("give at least two different prediction IDs")
            not_allowed = [i for i in ids if i not in allowed_ids]
            if not_allowed:
                raise ValueError(f"IDs not in the allowed list: {not_allowed}")
            return services.compare_by_ids(db, ids).model_dump()
        raise ValueError(f"unknown tool {name}")

    # ----- main loop -----
    def explain(self, db: Session, prediction: Prediction, metrics: dict,
                compare_ids: list[int] | None, question: str | None,
                training_ranges: dict | None = None) -> tuple[str, list[ToolCallRecord]]:
        allowed = {prediction.id, *(compare_ids or [])}
        details = {
            "prediction_id": prediction.id,
            "predicted_turnaround_days": prediction.predicted_turnaround_days,
            "model": prediction.model_name,
            "model_version": prediction.model_version,
            "model_metrics_on_test_data": metrics,
            "vehicle": prediction.vehicle,
        }
        user_text = "Prediction details:\n" + json.dumps(details, indent=2, default=str)
        if compare_ids:
            user_text += f"\n\nThe user wants this compared with prediction IDs: {sorted(compare_ids)}"
            user_text += f"\nAllowed IDs for compare_predictions: {sorted(allowed)}"
        user_text += "\n\n" + (f"User question: {question}" if question else "Explain this prediction.")

        messages = [{"role": "user", "content": user_text}]
        records: list[ToolCallRecord] = []

        for _ in range(self.max_rounds + 1):
            response = self._create(messages)
            if response.stop_reason == "refusal":
                raise LLMRefusalError("the LLM declined to answer this request")
            if response.stop_reason != "tool_use":
                text = "".join(b.text for b in response.content if b.type == "text").strip()
                if not text:
                    raise LLMUnavailableError("the LLM returned no text")
                return text, records

            messages.append({"role": "assistant", "content": response.content})
            results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue
                args = block.input if isinstance(block.input, dict) else {}
                try:
                    output = self._run_tool(block.name, args, db, prediction, allowed, training_ranges)
                    records.append(ToolCallRecord(tool=block.name, input=args, output=output))
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": json.dumps(output, default=str)})
                except (ValueError, services.NotFoundError) as exc:
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": f"Error: {exc}", "is_error": True})
            messages.append({"role": "user", "content": results})

        raise LLMUnavailableError("the LLM kept calling tools without finishing")

    def _create(self, messages):
        try:
            return self.client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
                output_config={"effort": "medium"},
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.AuthenticationError as exc:
            raise LLMUnavailableError("LLM API key is missing or invalid (set ANTHROPIC_API_KEY in .env)") from exc
        except anthropic.RateLimitError as exc:
            raise LLMUnavailableError("LLM rate limit reached, try again shortly") from exc
        except anthropic.APIStatusError as exc:
            log.error("LLM API error %s: %s", exc.status_code, exc.message)
            raise LLMUnavailableError(f"LLM API error ({exc.status_code})") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMUnavailableError("couldn't reach the LLM API") from exc
        except TypeError as exc:  # e.g. no credentials configured at all
            raise LLMUnavailableError(f"LLM client isn't configured: {exc}") from exc
