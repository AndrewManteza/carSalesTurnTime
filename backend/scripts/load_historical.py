"""
Creates the tables and loads Full_synthetic.csv into historical_vehicles.

    python scripts/load_historical.py              (uses DATABASE_URL from .env)
    python scripts/load_historical.py --replace    (empties the table first)
"""
from pathlib import Path
import argparse
import sys

import pandas as pd
from sqlalchemy import delete, func, insert, select

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
from app import config  # noqa: E402
from app.db import CSV_TO_DB, Database, HistoricalVehicle  # noqa: E402


def load(db: Database, csv_path: Path, replace: bool = False, chunk: int = 5000) -> int:
    db.create_tables()
    df = pd.read_csv(csv_path).rename(columns=CSV_TO_DB)[list(CSV_TO_DB.values())]
    df["date_added"] = pd.to_datetime(df["date_added"]).dt.date
    df["date_sold"] = pd.to_datetime(df["date_sold"]).dt.date
    rows = df.to_dict(orient="records")

    with db.SessionLocal() as s:
        existing = s.scalar(select(func.count()).select_from(HistoricalVehicle))
        if existing and not replace:
            print(f"historical_vehicles already has {existing} rows; use --replace to reload.")
            return existing
        if replace:
            s.execute(delete(HistoricalVehicle))
        for i in range(0, len(rows), chunk):
            s.execute(insert(HistoricalVehicle), rows[i:i + chunk])
        s.commit()
        return s.scalar(select(func.count()).select_from(HistoricalVehicle))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=str(BACKEND / "data" / "Full_synthetic.csv"))
    ap.add_argument("--replace", action="store_true")
    args = ap.parse_args()
    n = load(Database(config.DATABASE_URL), Path(args.csv), args.replace)
    print(f"historical_vehicles: {n} rows ({config.DATABASE_URL.split('@')[-1]})")
