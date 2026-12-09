"""Database tables and session handling (PostgreSQL, or SQLite for tests)."""
from collections.abc import Iterator
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON, Date, DateTime, Float, ForeignKey, Integer, String, Text,
    create_engine, text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class HistoricalVehicle(Base):
    """One row of Full_synthetic.csv."""
    __tablename__ = "historical_vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vehicle_model: Mapped[str] = mapped_column(String(20), index=True)
    mileage: Mapped[int] = mapped_column(Integer)
    maintenance_history: Mapped[str] = mapped_column(String(20))
    reported_issues: Mapped[int] = mapped_column(Integer)
    vehicle_age: Mapped[int] = mapped_column(Integer, index=True)
    fuel_type: Mapped[str] = mapped_column(String(20))
    transmission_type: Mapped[str] = mapped_column(String(20))
    engine_size: Mapped[int] = mapped_column(Integer)
    from_last_service: Mapped[int] = mapped_column(Integer)
    owner_type: Mapped[str] = mapped_column(String(20))
    service_history: Mapped[int] = mapped_column(Integer)
    accident_history: Mapped[int] = mapped_column(Integer)
    fuel_efficiency: Mapped[float] = mapped_column(Float)
    tire_condition: Mapped[str] = mapped_column(String(20))
    intensity: Mapped[float] = mapped_column(Float)
    need_maintenance: Mapped[int] = mapped_column(Integer)
    date_added: Mapped[date] = mapped_column(Date)
    average_price_sold: Mapped[float] = mapped_column(Float)
    last_price_sold: Mapped[float] = mapped_column(Float)
    turnaround_time: Mapped[int] = mapped_column(Integer)
    date_sold: Mapped[date] = mapped_column(Date)


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    vehicle: Mapped[dict] = mapped_column(JSON)           # the validated request body
    model_features: Mapped[dict] = mapped_column(JSON)    # the exact row sent to the pipeline
    predicted_turnaround_days: Mapped[float] = mapped_column(Float)
    model_name: Mapped[str] = mapped_column(String(50))
    model_version: Mapped[str] = mapped_column(String(50))
    mlflow_run_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

class Explanation(Base):
    __tablename__ = "explanations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    prediction_id: Mapped[int] = mapped_column(
        ForeignKey("predictions.id"), index=True
    )
    prompt_version: Mapped[str] = mapped_column(String(20))
    llm_model: Mapped[str] = mapped_column(String(100))
    question: Mapped[str | None] = mapped_column(Text, nullable=True)
    compare_with_prediction_ids: Mapped[list[int] | None] = mapped_column(
        JSON, nullable=True
    )
    explanation: Mapped[str] = mapped_column(Text)
    tool_calls: Mapped[list[dict]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

# CSV column -> table column
CSV_TO_DB = {
    "Vehicle_Model": "vehicle_model", "Mileage": "mileage",
    "Maintenance_History": "maintenance_history", "Reported_Issues": "reported_issues",
    "Vehicle_Age": "vehicle_age", "Fuel_Type": "fuel_type", "Transmission_Type": "transmission_type",
    "Engine_Size": "engine_size", "From last service": "from_last_service", "Owner_Type": "owner_type",
    "Service_History": "service_history", "Accident_History": "accident_history",
    "Fuel_Efficiency": "fuel_efficiency", "Tire_Condition": "tire_condition", "Intensity": "intensity",
    "Need_Maintenance": "need_maintenance", "Date_Added": "date_added",
    "Average_Price_Sold": "average_price_sold", "Last_Price_Sold": "last_price_sold",
    "Turnaround_Time": "turnaround_time", "Date_Sold": "date_sold",
}


class Database:
    def __init__(self, url: str):
        kwargs = {"connect_args": {"check_same_thread": False}} if url.startswith("sqlite") else {"pool_pre_ping": True}
        self.engine = create_engine(url, **kwargs)
        self.SessionLocal = sessionmaker(bind=self.engine, expire_on_commit=False)

    def create_tables(self) -> None:
        Base.metadata.create_all(self.engine)

    def ping(self) -> bool:
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def session(self) -> Iterator[Session]:
        db = self.SessionLocal()
        try:
            yield db
        finally:
            db.close()
