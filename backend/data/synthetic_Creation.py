
import numpy as np
import pandas as pd

def generate_marketplace_data(original_df, filename="Full_synthetic.csv", seed=42):

    rng = np.random.default_rng(seed)

    # Create a copy. Never modify the original dataset.
    df = original_df.copy(deep=True)

    # 1. Generate Date Added
    start_date = pd.Timestamp("2024-01-01")
    end_date = pd.Timestamp("2025-12-31")

    days_range = (end_date - start_date).days

    df["Date_Added"] = [
        start_date + pd.Timedelta(days=int(x))
        for x in rng.integers(0, days_range, size=len(df))
    ]

    # 2. Generate Average Market Price
    base_price = (
        35000
        - (df["Vehicle_Age"] * 1800)
        - (df["Mileage"] * 0.045)
        - (df["Reported_Issues"] * 700)
        - (df["Accident_History"] * 1800)
    )

    model_multipliers = {
        "Toyota Corolla": 1.00,
        "Toyota Camry": 1.15,
        "Honda Civic": 1.05,
        "Honda Accord": 1.15,
        "Hyundai Elantra": 0.90,
        "Nissan Sentra": 0.85
    }

    model_factor = (
        df["Vehicle_Model"]
        .map(model_multipliers)
        .fillna(1.0)
    )

    average_price = base_price * model_factor

    average_price *= rng.uniform(0.95, 1.05, len(df))

    df["Average_Price_Sold"] = np.maximum(
        average_price, 3000
    ).round(2)

    # 3. Generate Last Selling Price
    price_adjustment = rng.normal(0, 0.06, len(df))

    df["Last_Price_Sold"] = (
        df["Average_Price_Sold"] *
        (1 + price_adjustment)
    ).clip(lower=1000).round(2)

    # 4. Generate Turnaround Time
    turnaround = (
        15
        + (df["Vehicle_Age"] * 1.5)
        + (df["Reported_Issues"] * 4)
        + (df["Accident_History"] * 5)
        + (df["Mileage"] / 15000)
        + (df["Need_Maintenance"] * 7)
        + (
            (df["Last_Price_Sold"] /
             df["Average_Price_Sold"] - 1) * 80
        )
        + rng.normal(0, 7, len(df))
    )

    df["Turnaround_Time"] = np.clip(
        turnaround, 1, 180
    ).round().astype(int)

    # 5. Generate Date Sold
    df["Date_Sold"] = (
        df["Date_Added"] +
        pd.to_timedelta(df["Turnaround_Time"], unit="D")
    )

    # 6. Save modified copy to CSV
    df.to_csv(filename, index=False)

    print("Synthetic dataset generated successfully.")
    print(f"Original records: {len(original_df)}")
    print(f"Modified records: {len(df)}")
    print(f"Saved as: {filename}")

    return df
