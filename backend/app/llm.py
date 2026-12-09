"""
/explain: Gemini explains a stored Lasso prediction. It can call two tools,
both backed by the deterministic code in services.py:

get_similar_vehicles - comparable historical_vehicles rows for this prediction's vehicle
compare_vehicle_predictions - rank predictions the user asked to compare

The model only reads numbers from the prediction and tool results; it can't
produce or change a prediction.
"""
import json
import logging
import os
import re
import time
from pathlib import Path

from google import genai
from google.genai import errors, types
from sqlalchemy.orm import Session

from . import services
from .config import LLM_TIMEOUT_SECONDS, PROMPT_VERSION
from .db import Prediction
from .schemas import SimilarCriteria, ToolCallRecord

log = logging.getLogger(__name__)

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / f"{PROMPT_VERSION}.md"

if not PROMPT_PATH.is_file():
    raise RuntimeError(
        f"Prompt version '{PROMPT_VERSION}' was not found at {PROMPT_PATH}"
    )

SYSTEM_PROMPT = PROMPT_PATH.read_text(encoding="utf-8").strip()

TOOLS = [
    {
        "name": "get_similar_vehicles",
        "description": (
           "Returns comparable synthetic historical vehicle records from PostgreSQL "
           "for the vehicle in this prediction, using model type, age, mileage, "
           "issues, accidents and engine size. Returned turnaround times are "
           "synthetically generated values, not verified real sale times."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "How many vehicles to return, 1-10."},
            },
            "required": ["limit"],
        },
    },
    {
        "name": "compare_vehicle_predictions",
        "description": (
            "Ranks stored predictions from shortest to longest predicted turnaround and gives "
            "the gap in days. Only the prediction IDs listed in the request may be used."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "prediction_ids": {
                    "type": "array", "items": {"type": "integer"},
                    "description": "Two or more prediction IDs from the allowed list.",
                },
            },
            "required": ["prediction_ids"],
        },
    },
]


class LLMUnavailableError(RuntimeError):
    pass


class LLMRefusalError(RuntimeError):
    pass

REAL_SALES = re.compile(r"\b(?:real|actual|verified)(?:[- ]world)?(?: real)? sales?\b", re.IGNORECASE)
MARKDOWN = re.compile(r"\*\*|__|^\s*#{1,6}\s|^\s*\|.*\|\s*$", re.MULTILINE)


def _text_of(response) -> str:
    """The text parts of a reply, ignoring any tool calls in it."""
    candidate = response.candidates[0] if response.candidates else None
    parts = (candidate.content.parts or []) if candidate and candidate.content else []
    return "".join(p.text for p in parts if getattr(p, "text", None)).strip()


def check_explanation(text: str, predicted_days: int | float) -> list[str]:
    """Rule checks on Gemini's answer. Returns the broken rules (empty if fine)."""
    problems = []

    exact_value = f"{float(predicted_days):g}"           # 22.2 -> "22.2", 40.0 -> "40"
    rounded_value = str(round(float(predicted_days)))
    # A sentence-ending full stop after the number is fine; a further digit is not.
    number_pattern = rf"(?<![\d.])(?:{re.escape(exact_value)}|{re.escape(rounded_value)})(?!\.?\d)"
    if not re.search(number_pattern, text):
        problems.append("the stored prediction number is missing")

    if re.search(r"\bmiles?\b", text, flags=re.IGNORECASE):
        problems.append("the answer uses miles")

    # "not verified real sales" is the required wording; a claim without a nearby "not" is a problem.
    for match in REAL_SALES.finditer(text):
        before = text[max(0, match.start() - 25):match.start()].lower()
        if not re.search(r"\bnot\b|\bnever\b|n't\b", before):
            problems.append("the answer calls the records real sales")
            break

    if MARKDOWN.search(text):
        problems.append("the answer uses Markdown; write plain text")

    return problems

class Explainer:
    def __init__(self, model: str, max_rounds: int = 4, client=None):
        self.model = model
        self.max_rounds = max_rounds
        self._client = client

    @property
    def client(self):
        if self._client is None:
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                raise LLMUnavailableError("Set GEMINI_API_KEY in backend/.env.")
            self._client = genai.Client(
               api_key=api_key,
               http_options=types.HttpOptions(timeout=LLM_TIMEOUT_SECONDS * 1000),
)
        return self._client

    # ----- tools -----
    def _run_tool(self, name: str, args: dict, db: Session, prediction: Prediction,
                  allowed_ids: set[int], training_ranges: dict | None) -> dict:
        if name == "get_similar_vehicles":
            limit = args.get("limit", 5)
            if not isinstance(limit, int) or not 1 <= limit <= 10:
                raise ValueError("limit must be an integer from 1 to 10")
            criteria = SimilarCriteria.model_validate(prediction.vehicle)
            rows = services.find_similar(db, criteria, limit, training_ranges=training_ranges)
            return {"similarity_rule": services.SIMILARITY_RULE,
                    "results": [r.model_dump() for r in rows]}
        if name == "compare_vehicle_predictions":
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
                training_ranges: dict | None = None,
                prediction_range: dict | None = None) -> tuple[str, list[ToolCallRecord]]:
        allowed = {prediction.id, *(compare_ids or [])}
        details = {
            "prediction_id": prediction.id,
            "predicted_turnaround_days": prediction.predicted_turnaround_days,
            "model": prediction.model_name,
            "model_version": prediction.model_version,
            "model_metrics_on_test_data": metrics,
            "vehicle": prediction.vehicle,
        }
        if prediction_range:  # from TurnaroundModel.range_for; computed in code, not by the LLM
            details["likely_range_days"] = prediction_range
        user_text = "Prediction details:\n" + json.dumps(details, indent=2, default=str)
        if compare_ids:
            user_text += f"\n\nThe user wants this compared with prediction IDs: {sorted(compare_ids)}"
            user_text += f"\nAllowed IDs for compare_vehicle_predictions: {sorted(allowed)}"
        user_text += "\n\n" + (f"User question: {question}" if question else "Explain this prediction.")

        messages = [
            types.Content(role="user", parts=[types.Part.from_text(text=user_text)])
        ]
        records: list[ToolCallRecord] = []

        for round_index in range(self.max_rounds + 1):
            response = self._create(messages)
            candidate = response.candidates[0] if response.candidates else None

            if candidate and candidate.finish_reason in {
                "SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"
            }:
                raise LLMRefusalError("Gemini declined to answer this request.")

            model_content = candidate.content if candidate else None
            parts = (model_content.parts or []) if model_content else []
            calls = [
                part.function_call
                for part in parts
                if part.function_call is not None
            ]

            if not calls:
                explanation = (response.text or "").strip()
                if not explanation:
                    raise LLMUnavailableError("Gemini returned no explanation.")

                problems = check_explanation(
                    explanation, prediction.predicted_turnaround_days
                )
                if problems:
                    log.warning("Gemini explanation failed checks: %s", problems)
                    # Send the answer back so Gemini has something to rewrite.
                    messages.append(model_content or types.Content(
                        role="model", parts=[types.Part.from_text(text=explanation)]))
                    messages.append(
                        types.Content(
                            role="user",
                            parts=[
                                types.Part.from_text(
                                    text=(
                                        f"Your answer broke these rules: "
                                        f"{'; '.join(problems)}. Rewrite the whole answer "
                                        f"following the rules. Do not call any tools."
                                    )
                                )
                            ],
                        )
                    )
                    retry_response = self._create(messages)
                    retry_explanation = _text_of(retry_response)
                    retry_problems = check_explanation(
                        retry_explanation, prediction.predicted_turnaround_days
                    )
                    if retry_problems:
                        log.warning(
                            "Gemini explanation still failed checks: %s",
                            retry_problems,
                        )
                        raise LLMUnavailableError("Explanation failed checks")
                    explanation = retry_explanation

                return explanation, records

            if round_index == self.max_rounds:
                break

            messages.append(model_content)
            results = []
            for call in calls:
                args = dict(call.args or {})
                try:
                    output = self._run_tool(
                        call.name, args, db, prediction, allowed, training_ranges
                    )
                    records.append(
                        ToolCallRecord(tool=call.name, input=args, output=output)
                    )
                except (ValueError, services.NotFoundError) as exc:
                    output = {"error": str(exc)}
                    records.append(
                        ToolCallRecord(
                            tool=call.name,
                            input=args,
                            output={},
                            error=str(exc),
                        )
                    )

                results.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            id=call.id,
                            name=call.name,
                            response=json.loads(json.dumps(output, default=str)),
                        )
                    )
                )

            messages.append(types.Content(role="user", parts=results))

        raise LLMUnavailableError("Gemini reached the tool call limit.")

    def _create(self, messages):
        declarations = [
        types.FunctionDeclaration(
            name=tool["name"],
            description=tool["description"],
            parameters=tool["parameters"],
        )
        for tool in TOOLS
    ]
        for attempt in range(2):
            try:
                return self.client.models.generate_content(
                    model=self.model,
                    contents=messages,
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        tools=[types.Tool(function_declarations=declarations)],
                    ),
                )
            except errors.APIError as exc:
                log.warning("Gemini error %s: %s", exc.code, exc.message)
                if attempt == 0 and exc.code in {429, 503}:
                    time.sleep(2)
                    continue
                raise LLMUnavailableError(
                    f"Gemini API request failed (HTTP {exc.code})."
                ) from exc