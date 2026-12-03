"""
Feature rules shared by training (scripts/train_model.py) and the API.

Anything derived here must be derived the same way in both places, so both
import this module rather than repeating the logic.
"""
import pandas as pd

TARGET = "Turnaround_Time"

# Allowed values for categorical features (from Full_synthetic.csv).
CATEGORIES = {
    "Vehicle_Model": ["Bus", "Car", "Motorcycle", "SUV", "Truck", "Van"],
    "Fuel_Type": ["Diesel", "Electric", "Petrol"],
    "Transmission_Type": ["Automatic", "Manual"],
}
ORDINALS = {
    "Maintenance_History": ["Poor", "Average", "Good"],
    "Tire_Condition": ["Worn Out", "Good", "New"],
    "Owner_Type": ["First", "Second", "Third"],
}
NUMERIC = [
    "Mileage", "Reported_Issues", "Vehicle_Age", "Engine_Size", "From last service",
    "Service_History", "Accident_History", "Fuel_Efficiency", "Need_Maintenance",
    "Average_Price_Sold", "Last_Price_Sold", "Price_Ratio",
]
MONTH_FEATURE = "Listing_Month"

# Exact column names and order the pipeline is trained on.
FEATURES = list(CATEGORIES) + list(ORDINALS) + NUMERIC + [MONTH_FEATURE]

# Columns left out on purpose:
#   Intensity      - Mileage / Vehicle_Age, duplicates two features
#   Date_Sold      - only known after the sale (leaks the target)
#   Date_Added     - replaced by Listing_Month


def listing_month(date_added) -> int:
    """Listing_Month rule: calendar month (1-12) of the date the car was listed."""
    return int(pd.Timestamp(date_added).month)


def price_ratio(last_price: float, average_price: float) -> float:
    """Asking price relative to the market average (1.0 = priced at market)."""
    return float(last_price) / float(average_price)


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    """Adds Listing_Month and Price_Ratio to a frame that has the raw columns."""
    out = df.copy()
    out[MONTH_FEATURE] = pd.to_datetime(out["Date_Added"]).dt.month.astype(int)
    out["Price_Ratio"] = out["Last_Price_Sold"] / out["Average_Price_Sold"]
    return out
