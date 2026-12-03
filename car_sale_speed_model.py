"""
Linear regression for "how quickly will this car sell?"
Dataset: Predictive Maintenance in Logistics Fleets (Mendeley, j7ws452sr7 v1)

The dataset has no days-on-market column. The closest thing it has is
Need_Maintenance (1 = needs work, 0 = doesn't). The assumption here is that a
car that doesn't need maintenance can go on sale straight away and sells
faster, so the target is:

    Sale_Ready = 1 - Need_Maintenance   (1 = quick sale, 0 = slow sale)

A linear regression on a 0/1 target is a "linear probability model": the
prediction is a score roughly between 0 and 1 that reads as the chance the car
sells quickly. Scores are clipped to [0, 1] for reporting.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LinearRegression, RidgeCV, LassoCV, LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, mean_absolute_error,
                             mean_squared_error, r2_score, roc_auc_score)
from sklearn.model_selection import cross_val_score, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

DATA = Path(__file__).parent / "data"
train = pd.read_csv(DATA / "train_set.csv", encoding="utf-8-sig")
test = pd.read_csv(DATA / "test_set.csv", encoding="utf-8-sig")

for df in (train, test):
    df["Sale_Ready"] = 1 - df["Need_Maintenance"]

TARGET = "Sale_Ready"
numeric = ["Mileage", "Reported_Issues", "Vehicle_Age", "Engine_Size", "From last service",
           "Service_History", "Accident_History", "Fuel_Efficiency", "Intensity"]
ordinal = {
    "Maintenance_History": ["Poor", "Average", "Good"],
    "Tire_Condition": ["Worn Out", "Good", "New"],
    "Owner_Type": ["First", "Second", "Third"],
}
nominal = ["Vehicle_Model", "Fuel_Type", "Transmission_Type"]
features = numeric + list(ordinal) + nominal

X_train, y_train = train[features], train[TARGET]
X_test, y_test = test[features], test[TARGET]

prep = ColumnTransformer([
    ("num", StandardScaler(), numeric),
    ("ord", Pipeline([("enc", OrdinalEncoder(categories=list(ordinal.values()))),
                      ("sc", StandardScaler())]), list(ordinal)),
    ("nom", OneHotEncoder(drop="first"), nominal),
])

models = {
    "Linear regression (OLS)": LinearRegression(),
    "Ridge regression": RidgeCV(alphas=np.logspace(-3, 3, 13)),
    "Lasso regression": LassoCV(cv=5, random_state=0),
}

cv = KFold(5, shuffle=True, random_state=0)
results = []
fitted = {}
for name, model in models.items():
    pipe = Pipeline([("prep", prep), ("model", model)])
    cv_r2 = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="r2").mean()
    pipe.fit(X_train, y_train)
    raw = pipe.predict(X_test)
    score = np.clip(raw, 0, 1)
    results.append({
        "model": name,
        "cv_R2_train": cv_r2,
        "test_R2": r2_score(y_test, raw),
        "test_RMSE": mean_squared_error(y_test, raw) ** 0.5,
        "test_MAE": mean_absolute_error(y_test, raw),
        "test_accuracy@0.5": accuracy_score(y_test, score >= 0.5),
        "test_ROC_AUC": roc_auc_score(y_test, raw),
    })
    fitted[name] = pipe

# Logistic regression only as a yardstick, since the target is 0/1
logit = Pipeline([("prep", prep), ("model", LogisticRegression(max_iter=2000))]).fit(X_train, y_train)
p = logit.predict_proba(X_test)[:, 1]
results.append({"model": "Logistic regression (reference)", "cv_R2_train": np.nan,
                "test_R2": r2_score(y_test, p), "test_RMSE": mean_squared_error(y_test, p) ** 0.5,
                "test_MAE": mean_absolute_error(y_test, p),
                "test_accuracy@0.5": accuracy_score(y_test, p >= 0.5),
                "test_ROC_AUC": roc_auc_score(y_test, p)})

pd.set_option("display.width", 140)
res = pd.DataFrame(results).set_index("model").round(4)
print("Model comparison (target = Sale_Ready, 1 = sells quickly)\n")
print(res, "\n")

best_name = res.drop("Logistic regression (reference)")["test_R2"].idxmax()
best = fitted[best_name]
print(f"Chosen model: {best_name}\n")

names = best.named_steps["prep"].get_feature_names_out()
coefs = pd.Series(best.named_steps["model"].coef_, index=names).sort_values()
print("Coefficients (standardised; + means sells faster, - means slower):")
print(coefs.round(4).to_string(), "\n")

pred = np.clip(best.predict(X_test), 0, 1)
print("Confusion matrix at 0.5 (rows = actual slow/quick, cols = predicted slow/quick):")
print(confusion_matrix(y_test, pred >= 0.5), "\n")

out = test[features].copy()
out["actual_sale_ready"] = y_test
out["quick_sale_score"] = pred.round(4)
out["predicted_speed"] = np.where(pred >= 0.5, "Quick", "Slow")
out.to_csv(Path(__file__).parent / "test_predictions.csv", index=False)
res.to_csv(Path(__file__).parent / "model_comparison.csv")
print("Saved test_predictions.csv and model_comparison.csv")
