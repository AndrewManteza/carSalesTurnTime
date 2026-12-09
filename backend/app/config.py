import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")

# PostgreSQL in normal use, e.g. postgresql+psycopg://user:password@localhost:5432/turnaround
# Falls back to a local SQLite file so the API can start without a database server.
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{(BACKEND_DIR / 'local.db').as_posix()}")

MODEL_PATH = Path(os.environ.get("MODEL_PATH", BACKEND_DIR / "models" / "lasso_pipeline.joblib"))
METADATA_PATH = MODEL_PATH.with_suffix(".json")

# Where to read the model's metrics from. If unset or unreachable, the API uses
# the metrics copied into the metadata file by the same training run.
MLFLOW_TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", f"sqlite:///{(BACKEND_DIR / 'mlflow.db').as_posix()}")

LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-3.5-flash-lite")
PROMPT_VERSION = os.environ.get("PROMPT_VERSION", "v3")
LLM_TIMEOUT_SECONDS = int(os.environ.get("LLM_TIMEOUT_SECONDS", "30"))
LLM_MAX_TOOL_ROUNDS = int(os.environ.get("LLM_MAX_TOOL_ROUNDS", "4"))

# Browsers treat localhost and 127.0.0.1 as different origins, so both are listed.
CORS_ORIGINS = [o.strip() for o in os.environ.get(
    "CORS_ORIGINS",
    "http://localhost:5173,http://localhost:3000,http://127.0.0.1:5173,http://127.0.0.1:3000",
).split(",") if o.strip()]
