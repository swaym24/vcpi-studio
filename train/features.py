"""Feature engineering shared by training and the API (single source of truth)."""
import numpy as np

# Only profile/plan attributes. Everything that is an input to the VCPI formula is excluded,
# AND so are its near-duplicates: Avg_Monthly_Spend (= TotalCharges / tenure) correlates 0.996
# with MonthlyCharges, so v1 was quietly feeding the dropped column back in.
BASE_CAT = ["gender", "Partner", "Dependents", "PhoneService", "MultipleLines", "InternetService",
            "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV",
            "StreamingMovies", "PaperlessBilling", "PaymentMethod"]
BASE_NUM = ["SeniorCitizen", "tenure"]
SERVICES = ["PhoneService", "MultipleLines", "OnlineSecurity", "OnlineBackup", "DeviceProtection",
            "TechSupport", "StreamingTV", "StreamingMovies"]

def engineer(X):
    X = X[BASE_CAT + BASE_NUM].copy()
    X["Tenure_Log"] = np.log1p(X["tenure"])
    X["Active_Services_Count"] = (X[SERVICES] == "Yes").sum(axis=1)
    X["Streaming_Services_Count"] = (X[["StreamingTV", "StreamingMovies"]] == "Yes").sum(axis=1)
    X["Protection_Services_Count"] = (X[["OnlineSecurity", "TechSupport", "DeviceProtection"]] == "Yes").sum(axis=1)
    return X

NUM = BASE_NUM + ["Tenure_Log", "Active_Services_Count", "Streaming_Services_Count", "Protection_Services_Count"]
CAT = BASE_CAT

